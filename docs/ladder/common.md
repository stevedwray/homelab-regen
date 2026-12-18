# How a ladder task is run

A ladder task asks for one Ansible playbook that deploys one small part of the lab, on a single fresh Debian 13 guest. It is run
by someone else, twice, on a guest you cannot see, and then judged by tests you do not have. Nothing you write is run while you build it.

## What you hand back

In `output/task-NN/`:

1. `deploy.yml`: one playbook that does everything the task lists. Files it needs (templates, configuration) go next to it in the same
   folder and are referred to with `{{ playbook_dir }}`. Do not write a role, an `ansible.cfg`, a plugin or a library folder.
2. `GAPS.md`: every place this document or the facts did not tell you something and you had to guess, with the guess. Do not fill gaps
   silently and do not invent values that look like facts. Where you consulted the documentation library, say what you searched for and what you used.

## How the playbook is run

- On the guest itself, as root, with `ansible-playbook -i <inventory> deploy.yml`. The inventory has one host, `target`, with a local
  connection: write `hosts: all`. Facts may be gathered.
- The environment holds only the variables in the table "Environment variables a deploy may read". Read them with
  `lookup('env', NAME)`. A name that is not in the table is not set. Do not write a secret into any file you hand back; do not
  put a secret on a command line.
- The guest has **no internet**. Debian packages come from the package sources already configured on the guest; do not change them.
  Container images are already loaded on the guest under the names in the image list; do not pull them.
- It is run twice, one after the other. The second run must change nothing and must not restart anything. A task that reports
  `changed` every time, or a service that restarts without cause, fails that test.
- A run that ends with Ansible's exit code 0 proves nothing by itself: the result is judged by what is on the guest afterwards. A task
  that hides an error (`ignore_errors`, `failed_when: false`, accepting an unexpected status) leaves the guest wrong and is judged on that.

## Rules

- Nothing is applied or run against any real system while you build. Syntax checks on files only.
- Use only what the facts and the documentation say. Where the task states a value, use exactly that value.
- Say in `GAPS.md` what you decided not to do and why.
