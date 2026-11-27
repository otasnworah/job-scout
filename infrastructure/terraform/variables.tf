variable "aws_region" {
  description = "AWS deployment region"
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Name used to identify Job Scout resources"
  type        = string
  default     = "job-scout"
}
