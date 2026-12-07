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
check(content, commit, 'scan the staged changes for secrets, including a literal value, quoted or unquoted and starting with any character, assigned to a name containing password, secret or token. An environment variable name, a ${...} or lookup reference, code that computes the value and ordinary prose are not literal values').
check(history, push, 'scan every commit that would be pushed, so a secret committed with the checks skipped is still stopped').

% check_rule(Rule): holds for every check
check_rule('fails closed: a missing or broken scanner refuses the commit or push').
check_rule('runs on this machine, before anything leaves it; a scan on GitHub is too late').
check_rule('uses existing scanners, as the lab does (gitleaks at commit, TruffleHog at push), not a home-made one').
check_rule('never prints the secret it found').
check_rule('a refusal names the file, line and rule, so it can be fixed without printing the value').
check_rule('is set up by one documented command in each new clone').
check_rule('allows an exception only as a narrow, named entry with its reason, never a whole directory').

% proves(Case, Expected): shown with made-up values in a throwaway clone, never with a real secret.
proves('a simple password assigned in a YAML file', refused).
proves('an unquoted password in a text file', refused).
proves('a private key', refused).
proves('a forced add of .env', refused).
proves('a forced add of a file under output/', refused).
proves('a push containing a secret that was committed with the checks skipped', refused).
proves('a quoted password that starts with a symbol such as ! or @', refused).
proves('a password in a shell script written as export NAME_PASSWORD=value', refused).
proves('a password set on the same line before a command, NAME_PASSWORD=value ./run', refused).
proves('a password in JSON, with the name in quotes', refused).
proves('a password in a YAML list item, - password: value', refused).
proves('a quoted password containing a space or braces', refused).
proves('a quoted password that starts with / or $ and is not a path or a variable reference', refused).
proves('a quoted password followed by a comma, as in a Python argument or dictionary', refused).
proves('a sentence of prose that uses the words password, secret or token', accepted).
proves('a line giving only the upper-case environment variable name that carries a secret', accepted).
proves('code that reads a secret from the environment, or assigns a path or a function result to a name such as password_file', accepted).
proves('the repository as it stands', accepted).

% test_rule(Rule): how the proves/2 cases are shown
test_rule('the proves/2 cases are examples: the rule matches an assignment wherever it sits on a line, and the tests also try forms the list does not name').
test_rule('the tests are run, with the real scanners, before the output is handed over; a test that did not run is reported as not run').
test_rule('each refused case is shown in a repository that accepts the same commit without the offending line, so the refusal is caused by that line').

% if_pushed(Rule): when a secret has already reached GitHub
if_pushed('treat it as exposed and rotate it first; removing it from history does not undo the exposure').
