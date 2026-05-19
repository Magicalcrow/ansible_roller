# syntax=docker/dockerfile:1.7

FROM alpine:3.20

# shadow: feature-complete useradd (busybox's adduser lacks the flags we need).
# iproute2-ss: `ss` for the healthcheck (busybox's `ss` is too limited).
RUN apk add --no-cache \
        openssh-server python3 sudo \
        shadow iproute2-ss \
 && mkdir -p /run/sshd

COPY --chmod=0440 <<EOF /etc/sudoers.d/ansible
ansible ALL=(ALL) NOPASSWD:ALL
EOF

# `passwd -d` unlocks the initially-locked account so sshd accepts pubkey logins.
RUN useradd --create-home --shell /bin/sh --user-group ansible \
 && passwd -d ansible

COPY docker/target-entrypoint.sh /usr/local/bin/target-entrypoint.sh
RUN chmod +x /usr/local/bin/target-entrypoint.sh

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
    CMD ss -ltn '( sport = :22 )' | grep -q LISTEN || exit 1

ENTRYPOINT ["/usr/local/bin/target-entrypoint.sh"]
CMD ["/usr/sbin/sshd", "-D", "-e"]
