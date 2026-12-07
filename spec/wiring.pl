:- discontiguous wiring/3, wiring_caution/2.
% What a new guest must be wired into, in files that already exist. The builder delivers these as ADDITIONS (snippets), never as replacement files.
% Read from the target repository on 2026-12-07.

% wiring(Id, File, What)
wiring(terraform_variable, 'terraform/lxc/variables.tf', 'declare every new lab_ip_* name: variable "<name>" { description = "..." type = string default = "" }').
wiring(template_variable, 'terraform/lxc/main.tf', 'add the same name to local.stack_template_vars as <name> = var.<name>; stack.yaml is rendered with only the names in that map, and an unknown one fails the plan').
wiring(env_values, '.env.<node>', 'LAB_IP_<X> and TF_VAR_lab_ip_<x>').
wiring(secret_entry, 'secrets/manifest.json', 'add entries["services/<name>"] = {"fields": [<the new variable names>]} and list "services/<name>" in profiles["<node>"].entries').

% wiring_caution(Id, Text)
wiring_caution(secret_entry, 'the secret loader fails closed: once the entry is listed in a profile, EVERY run with that profile fails until the values exist in the secret store. The operator creates the values (and refreshes the read policy) before this change is merged. State this in the output').
wiring_caution(secret_entry, 'the new node\'s profile lists only entries the new store holds; a guest\'s code reads only its own variables. The one deploy identity can read every services and shared entry, as policy/3 grants').

wiring_caution(flow_record, 'the target repository loads all flow records together: one record with a status it does not accept (such as proposed) stops the firewall check for EVERY deploy on the firewalled nodes. A proposed flow must be approved or removed before the files are merged').

% smoke_test_contract: how the orchestrator runs it
smoke_test_runs('executable; run by provision.sh with REPO_ROOT set and the wrapper environment (PVE_ENV, LAB_IP_*); no other variables are provided').

wiring(other_guest_flow, 'terraform/lxc/flows/to/<other hostname>.yaml', 'when a flow_in/4 names this guest as the source, deliver that record as an addition to the OTHER guest\'s file').
wiring_caution(secret_entry, 'list a variable in only one entry: one already provided by another service\'s entry (such as the new CA\'s provisioner password) is not repeated').
