# Secret Entry Addition

## File: `secrets/manifest.json`

Add the following entry to `entries["services/step-ca-2"]`:

```json
{
  "fields": [
    "STEP_CA_2_PASSWORD",
    "STEP_CA_2_PROVISIONER_PASSWORD"
  ]
}
```

Also add `"services/step-ca-2"` to `profiles["<node>"].entries` (where `<node>` is `pve-lab`).

## Cautions

1. **Secret loader fails closed**: Once the entry is listed in a profile, every run with that profile fails until the values exist in the secret store. The operator must create the values (and refresh the read policy) before this change is merged.

2. **Node-specific profile**: The new node's profile lists only entries the new store holds; a guest's code reads only its own variables. The one deploy identity can read every services and shared entry as policy/3 grants.

3. **No duplicate variables**: List a variable in only one entry. A variable already provided by another service's entry (such as the new CA's provisioner password) is not repeated.

4. **Two required secrets**:
   - `STEP_CA_2_PASSWORD`: Passphrase of the root and intermediate keys
   - `STEP_CA_2_PROVISIONER_PASSWORD`: Passphrase of the ACME provisioner
