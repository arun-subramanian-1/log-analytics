resource "aws_opensearch_domain" "main" {
  domain_name    = "${var.name}-search"
  engine_version = "OpenSearch_2.11"

  cluster_config {
    instance_type  = "t3.small.search"
    instance_count = 2
  }

  vpc_options {
    subnet_ids = [var.subnet_ids[0]]
  }

  encrypt_at_rest { enabled = true }
  node_to_node_encryption { enabled = true }
  domain_endpoint_options {
    enforce_https = true
  }
}

output "endpoint" { value = aws_opensearch_domain.main.endpoint }
