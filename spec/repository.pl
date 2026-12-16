% Where things are in the target repository, and what the tools it uses accept. Read from the real repository and the installed
% tools on 2026-12-16, not from any draft. A path or a parameter that is not here does not exist.
:- discontiguous repo_dir/3, tool_options/2, tool_note/2, play_note/1.

% repo_dir(Name, PathInRepository, FromAPlaybook): FromAPlaybook is how a task in a playbook in the playbooks folder writes it.
repo_dir(playbooks, 'terraform/lxc/ansible/playbooks', '{{ playbook_dir }}').
repo_dir(templates, 'terraform/lxc/ansible/playbooks/templates', '{{ playbook_dir }}/templates').
repo_dir(repository_root, '.', '{{ playbook_dir }}/../../../..').
repo_dir(root_certificates, 'certs', '{{ playbook_dir }}/../../../../certs').
% The root certificate of the new CA is certs/homelab-root.<PVE_ENV>.crt: for this lab certs/homelab-root.pve-lab.crt.
% There is no certs folder under terraform/ or terraform/lxc/.

play_note('A path in the repository is read on the machine that runs Ansible (the controller). The guest has no copy of the repository. A copy or template task takes its source from the controller unless it sets remote_src: true; a stat, lookup(file) or slurp of a repository path needs delegate_to: localhost.').
play_note('A role named in uses_role/2 only runs if the playbook applies it (the roles: list, or include_role). A role that is only mentioned in a comment is not applied.').
play_note('The names in the table of environment variables are environment variables: read them with lookup(env, NAME). An Ansible variable of the same name does not exist unless the playbook sets it. A variable set in one task\'s vars is not visible to other tasks or to the play\'s vars.').
play_note('A retry loop needs until: with a condition on the registered result. until: true never waits.').

tool_options(community_docker_docker_compose_v2,
             [api_version, assume_yes, build, ca_path, check_files_existing, cli_context, client_cert, client_key, definition, dependencies,
              docker_cli, docker_host, env_files, files, ignore_build_events, profiles, project_name, project_src, pull, recreate,
              remove_images, remove_orphans, remove_volumes, renew_anon_volumes, scale, services, state, timeout, tls, tls_hostname,
              validate_certs, wait, wait_timeout]).
tool_note(community_docker_docker_compose_v2, 'collection version 5.0.4. state is absent, stopped, restarted or present. There is no validate parameter: to check a compose file run `docker compose -f FILE config -q` in a command task; starting the stack with state: present also fails on an invalid file.').
