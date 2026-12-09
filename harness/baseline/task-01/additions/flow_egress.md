- id: fw-step-ca-2--egress-2--tcp-3128
  from: step-ca-2
  service: egress-proxy
  why: allowed internet hosts
  status: proposed
  trigger: runtime
  evidence:
  - spec/network.pl: allowed_out(step_ca,egress,tcp,3128,run,'allowed internet hosts')
