# Terraform Variable Addition

## File: `terraform/lxc/variables.tf`

Add the following variable declaration:

```hcl
variable "lab_ip_step_ca_2" {
  description = "IP address for step-ca-2 guest"
  type        = string
  default     = ""
}
```

## Cautions

- This variable must match the value in `spec/environment/step_ca.pl`: `value(step_ca, address_variable, 'lab_ip_step_ca_2')`
- The variable is used in `terraform/lxc/main.tf` in the `local.stack_template_vars` map
