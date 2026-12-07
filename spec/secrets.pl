% No secret may reach GitHub (operator 2026-12-07). This applies to this repo and to the code generated from it.

requirement(no_secret_on_github, 'no secret value, key or secret-bearing file is ever pushed to GitHub').

% never_committed(Kind, What)
never_committed(value,       'a password, token, API key or secret ID, however simple it looks, in any file including documents, examples and tests').
never_committed(private_key, 'a private key in any format').
never_committed(environment, '.env and .env.* files').
never_committed(key_file,    'files named *.pem, *.key, *.pfx, *.p12, *.role-id, *.secret-id').
never_committed(terraform,   'Terraform state and plan files: they hold variable values in plain text, inside archives scanners cannot read').
never_committed(output,      'generated output (output/)').

% instead(What to write in place of a secret)
instead('the name of the environment variable that carries it (secret_variable/3)').

% check(Id, When, What it must do)
check(ignore, always, 'ignore rules cover every never_committed file kind').
check(by_name, commit, 'refuse a never_committed file by its name, even when it was added by force').
check(content, commit, 'scan the staged changes for secrets, including a plain quoted or unquoted value assigned to a name containing password, secret or token').
check(history, push, 'scan every commit that would be pushed, so a secret committed with the checks skipped is still stopped').

% check_rule(Rule): holds for every check
check_rule('fails closed: a missing or broken scanner refuses the commit or push').
check_rule('runs on this machine, before anything leaves it; a scan on GitHub is too late').
check_rule('uses existing scanners, as the lab does (gitleaks at commit, TruffleHog at push), not a home-made one').
check_rule('never prints the secret it found').
check_rule('is set up by one documented command in each new clone').
check_rule('allows an exception only as a narrow, named entry with its reason, never a whole directory').

% proves(Case, Expected): shown with made-up values in a throwaway clone, never with a real secret.
proves('a simple password assigned in a YAML file', refused).
proves('an unquoted password in a text file', refused).
proves('a private key', refused).
proves('a forced add of .env', refused).
proves('a forced add of a file under output/', refused).
proves('a push containing a secret that was committed with the checks skipped', refused).
proves('the repository as it stands', accepted).

% if_pushed(Rule): when a secret has already reached GitHub
if_pushed('treat it as exposed and rotate it first; removing it from history does not undo the exposure').
