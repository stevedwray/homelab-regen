# Template Variable Addition

## File: `terraform/lxc/main.tf`

Add the following to the `local.stack_template_vars` map:

```hcl
lab_ip_step_ca_2 = var.lab_ip_step_ca_2
```

## Cautions

- The variable name must exactly match the one declared in `variables.tf`
- The stack.yaml is rendered using only the names in this map; an unknown name will fail the plan
- This ensures the IP address is available for rendering the stack configuration
