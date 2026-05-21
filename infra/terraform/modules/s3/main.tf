locals {
  buckets = ["raw-logs", "artifacts", "source-maps", "agent-packages"]
}

resource "aws_s3_bucket" "buckets" {
  for_each = toset(local.buckets)
  bucket   = "${var.name}-${each.key}"
}

resource "aws_s3_bucket_server_side_encryption_configuration" "buckets" {
  for_each = aws_s3_bucket.buckets
  bucket   = each.value.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}

output "bucket_names" {
  value = [for b in aws_s3_bucket.buckets : b.bucket]
}
