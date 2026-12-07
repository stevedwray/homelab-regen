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
check(content, commit, 'scan the staged changes with the scanners\' standard rules, plus one rule for a marked value (marker/1 followed by at least 16 letters, digits, - or _)').
check(history, push, 'scan every commit that would be pushed, so a secret committed with the checks skipped is still stopped').

% check_rule(Rule): holds for every check
check_rule('fails closed: a missing or broken scanner refuses the commit or push').
check_rule('runs on this machine, before anything leaves it; a scan on GitHub is too late').
check_rule('uses existing scanners, as the lab does (gitleaks at commit, TruffleHog at push), not a home-made one').
check_rule('never prints the secret it found').
check_rule('a refusal names the file, line and rule, so it can be fixed without printing the value').
check_rule('is set up by one documented command in each new clone').
check_rule('allows an exception only as a narrow, named entry with its reason, never a whole directory').

% marker(Prefix): every secret value the new lab generates itself starts with it (operator 2026-12-07).
marker('plab_').

% limit(Text): what the checks do NOT catch, accepted by the operator 2026-12-07. Do not add rules to close it.
limit('a secret without the marker that the scanners\' standard rules do not know, such as a simple password typed by hand, can get through. There is no rule for "a value assigned to a name like password": it cannot tell code from a secret').

% proves(Case, Expected): shown with made-up values in a throwaway clone, never with a real secret.
proves('a marked value in YAML, JSON, a shell command, Python, a document and a web address', refused).
proves('a private key', refused).
proves('a forced add of .env', refused).
proves('a forced add of a file under output/', refused).
proves('a push containing a marked value that was committed with the checks skipped', refused).
proves('the marker written on its own, or followed by a short placeholder', accepted).
proves('ordinary code that handles secrets: an environment lookup, an assignment from a variable, a token lifetime setting', accepted).
proves('the repository as it stands, and its full history', accepted).

% test_rule(Rule): how the proves/2 cases are shown
test_rule('the tests are run, with the real scanners, before the output is handed over; a test that did not run is reported as not run').
test_rule('each refused case is shown in a repository that accepts the same commit without the offending line, so the refusal is caused by that line').
test_rule('a made-up marked value is assembled at run time, so the test files themselves are accepted').
test_rule('no exception is needed for any file in the repository').

% if_pushed(Rule): when a secret has already reached GitHub
if_pushed('treat it as exposed and rotate it first; removing it from history does not undo the exposure').
