% role_reviewed(Role, GitTree): the version of the role's code that its description in roles.pl was read against.
% check_roles.py reports a role whose code has changed since. Record a new id only after re-reading the role.
:- dynamic role_reviewed/2.
role_reviewed(lxc_base, '89e18f0a34454e42f620c9bd2f13055f9981d18a').
role_reviewed(node_exporter, '984463b68f8b1d8790113ba63f440676a5a9664c').
role_reviewed(rsyslog_forward, 'da127708fcd3e6962df17abd2b9b879ce52e3e1a').
role_reviewed(portainer_agent_retire, 'd3fcf74f0960f5d71c70be7b86a912096465e949').
role_reviewed(unattended_upgrades, 'c5aa9d5cd4d26a31fe931e2df51500002ab1b554').
role_reviewed(docker_base, '1e41d5835b42c8e063ecf940df58b352d47a1eb0').
role_reviewed(lxc_tls, '5561e931af48abf15a70a34bd8f1d46c276dc90f').
role_reviewed(technitium_zone, '3ed66b2438d91092e4fe3ef2f7e26fcc94640c70').
role_reviewed(technitium_dns_record, 'bb1935ef9fcbd794e0e076d5971a18bc548eda22').
role_reviewed(harbor_installer, 'd15cb508209d439e5a222c30761c6c0dc455d12a').
role_reviewed(harbor_postconfigure, '103c923fbc9e4f776ee1b0748dbda2b304e934a5').
role_reviewed(harbor_repull, '72377fd504ff8363edd7efd0ccbc3c7aab362594').
