#!/bin/sh
# POSIX-only — no bashisms. `pipefail` is non-POSIX but supported by Alpine's
# busybox ash (>= 1.30), so we keep the smaller image instead of pulling bash.

set -euo pipefail

ssh-keygen -A >/dev/null

if [ ! -f /secrets/authorized_keys ]; then
    echo "FATAL: /secrets/authorized_keys is missing — run 'ansible-playbook ansible/up.yaml' first." >&2
    exit 1
fi

install -d -m 700 -o ansible -g ansible /home/ansible/.ssh
install -m 600 -o ansible -g ansible /secrets/authorized_keys /home/ansible/.ssh/authorized_keys

exec "$@"
