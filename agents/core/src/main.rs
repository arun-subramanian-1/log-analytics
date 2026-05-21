//! Portal desktop agent — registers device, uploads logs, polls collection commands.

use clap::{Parser, Subcommand};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs;
use std::path::PathBuf;
use std::time::Duration;

#[derive(Parser)]
#[command(name = "portal-agent", about = "Log Analytics Portal endpoint agent")]
struct Cli {
    #[arg(long, default_value = "http://localhost:8001")]
    ingestion_url: String,
    #[arg(long, default_value = "default-tenant")]
    tenant_id: String,
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    Register {
        #[arg(long)]
        hostname: String,
        #[arg(long, default_value = "windows")]
        os: String,
        #[arg(long, default_value = "0.1.0")]
        agent_version: String,
    },
    Upload {
        #[arg(long)]
        case_id: String,
        #[arg(long)]
        file: PathBuf,
        #[arg(long, default_value = "raw_text")]
        log_type: String,
    },
    Poll {
        #[arg(long)]
        device_id: String,
    },
    Heartbeat {
        #[arg(long)]
        device_id: String,
    },
}

#[derive(Serialize)]
struct RegisterBody {
    tenant_id: String,
    hostname: String,
    os: String,
    os_version: String,
    agent_version: String,
}

#[derive(Deserialize)]
struct RegisterResponse {
    device_id: String,
}

#[derive(Deserialize)]
struct CollectionCommand {
    request_id: String,
    case_id: String,
    manifest: serde_json::Value,
}

fn config_path() -> PathBuf {
    dirs::config_dir()
        .unwrap_or_else(|| PathBuf::from("."))
        .join("portal-agent")
        .join("config.json")
}

fn save_device_id(device_id: &str) {
    let path = config_path();
    if let Some(parent) = path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    let _ = fs::write(&path, format!(r#"{{"device_id":"{}"}}"#, device_id));
}

fn load_device_id() -> Option<String> {
    let data = fs::read_to_string(config_path()).ok()?;
    serde_json::from_str::<serde_json::Value>(&data)
        .ok()?
        .get("device_id")?
        .as_str()
        .map(String::from)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::parse();
    let client = reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(120))
        .build()?;

    match cli.command {
        Commands::Register {
            hostname,
            os,
            agent_version,
        } => {
            let body = RegisterBody {
                tenant_id: cli.tenant_id.clone(),
                hostname,
                os: os.clone(),
                os_version: std::env::consts::OS.to_string(),
                agent_version,
            };
            let resp: RegisterResponse = client
                .post(format!("{}/api/v1/agent/register", cli.ingestion_url))
                .json(&body)
                .send()?
                .error_for_status()?
                .json()?;
            save_device_id(&resp.device_id);
            println!("Registered device_id={}", resp.device_id);
        }
        Commands::Upload {
            case_id,
            file,
            log_type,
        } => {
            let bytes = fs::read(&file)?;
            let checksum = format!("{:x}", Sha256::digest(&bytes));
            let part = reqwest::blocking::multipart::Part::bytes(bytes)
                .file_name(file.file_name().unwrap_or_default().to_string_lossy().to_string())
                .mime_str("text/plain")?;
            let form = reqwest::blocking::multipart::Form::new()
                .text("case_id", case_id)
                .text("log_type", log_type)
                .part("file", part);
            let resp = client
                .post(format!("{}/api/v1/batches/upload", cli.ingestion_url))
                .header("X-Tenant-ID", &cli.tenant_id)
                .multipart(form)
                .send()?
                .error_for_status()?
                .text()?;
            println!("Upload OK checksum={} response={}", checksum, resp);
        }
        Commands::Poll { device_id } => {
            let commands: Vec<CollectionCommand> = client
                .get(format!(
                    "{}/api/v1/devices/{}/commands",
                    cli.ingestion_url, device_id
                ))
                .header("X-Tenant-ID", &cli.tenant_id)
                .send()?
                .error_for_status()?
                .json()?;
            if commands.is_empty() {
                println!("No pending commands");
            } else {
                for cmd in commands {
                    println!(
                        "Collection request {} for case {}: {}",
                        cmd.request_id,
                        cmd.case_id,
                        cmd.manifest
                    );
                }
            }
        }
        Commands::Heartbeat { device_id } => {
            let resolved = load_device_id().unwrap_or(device_id);
            let body = serde_json::json!({
                "tenant_id": cli.tenant_id,
                "device_id": resolved,
            });
            client
                .post(format!("{}/api/v1/agent/heartbeat", cli.ingestion_url))
                .json(&body)
                .send()?
                .error_for_status()?;
            println!("Heartbeat OK device_id={}", resolved);
        }
    }
    Ok(())
}
