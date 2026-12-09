- id: fw-step-ca-2--graylog-2--tcp-514
  from: step-ca-2
  service: graylog-syslog-tcp
  why: logs
  status: proposed
  trigger: runtime
  evidence:
  - spec/network.pl: allowed_out(step_ca,graylog,tcp,514,run,logs)
