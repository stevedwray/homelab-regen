"""Reads YAML the way Ansible does as far as its own tags go: `!unsafe`, `!vault` and `!vault-encrypted` are valid in a playbook, and plain
yaml.safe_load refuses the whole file for one of them. Any other tag stays an error, as it is for Ansible.

`!unsafe` gives the plain value. An encrypted value cannot be read here and gives the text VAULT.
"""
import yaml


class Loader(yaml.SafeLoader):
    """SafeLoader and Ansible's own tags. A class of its own, so nothing else that loads YAML changes."""


def _unsafe(loader: Loader, node):
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node, deep=True)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node, deep=True)
    return loader.construct_scalar(node)


Loader.add_constructor("!unsafe", _unsafe)
for _tag in ("!vault", "!vault-encrypted"):
    Loader.add_constructor(_tag, lambda loader, node: "VAULT")


def load(text: str):
    return yaml.load(text, Loader=Loader)


def load_all(text: str):
    return yaml.load_all(text, Loader=Loader)
