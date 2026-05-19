"""Ansible execution: materialise a private_data_dir, run, capture events."""

from __future__ import annotations

import asyncio
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import ansible_runner
import yaml
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from roller.crypto import decrypt
from roller.db import SessionMaker
from roller.models import AnsibleRole, Run, RunLog, RunStatus, Target


@dataclass(frozen=True, slots=True)
class _Plan:
    name: str  # target name; also the inventory alias so `inventory_hostname` matches
    hostname: str
    username: str
    password: str | None
    ssh_key: str | None
    roles: list[tuple[str, str]]


async def execute_run(run_id: UUID) -> None:
    try:
        await _do_execute(run_id)
    except Exception as exc:
        await _finalise(run_id, status=RunStatus.failed, rc=None, events=[("event", f"runner error: {exc}")])


async def _do_execute(run_id: UUID) -> None:
    async with SessionMaker() as session:
        run = await session.get(Run, run_id)
        if run is None:
            return
        target = await session.get(Target, run.target_id)
        role = await session.get(AnsibleRole, run.role_id)
        if target is None or role is None:
            raise ValueError(f"run {run_id} references a missing target or role")
        if not target.encrypted_ssh_key and not target.encrypted_password:
            raise ValueError(f"target '{target.name}' has no credentials configured")
        chain = await _resolve_chain(session, role)
        run.status = RunStatus.running
        await session.commit()
        plan = _Plan(
            name=target.name,
            hostname=target.hostname,
            username=target.username,
            password=decrypt(target.encrypted_password) if target.encrypted_password else None,
            ssh_key=decrypt(target.encrypted_ssh_key) if target.encrypted_ssh_key else None,
            roles=[(r.name, r.tasks_yaml) for r in chain],
        )

    rc, status, events = await asyncio.to_thread(_run_ansible, plan)
    await _finalise(run_id, status=RunStatus.successful if status == "successful" else RunStatus.failed, rc=rc, events=events)


async def _finalise(run_id: UUID, *, status: RunStatus, rc: int | None, events: list[tuple[str, str]]) -> None:
    async with SessionMaker() as session:
        run = await session.get(Run, run_id)
        if run is None:
            return
        for seq, (stream, line) in enumerate(events):
            session.add(RunLog(run_id=run.id, seq=seq, stream=stream, line=line))
        run.status, run.rc, run.finished_at = status, rc, datetime.now(UTC)
        await session.execute(update(Target).where(Target.id == run.target_id).values(current_run_id=None))
        await session.commit()


async def _resolve_chain(session: AsyncSession, root: AnsibleRole) -> list[AnsibleRole]:
    """Topological apply order with cycle detection."""
    ordered: list[AnsibleRole] = []
    visited, in_path = set[str](), set[str]()

    async def visit(role: AnsibleRole) -> None:
        if role.name in in_path:
            raise ValueError(f"role dependency cycle through '{role.name}'")
        if role.name in visited:
            return
        in_path.add(role.name)
        for dep in role.depends_on or []:
            row = (await session.execute(select(AnsibleRole).where(AnsibleRole.name == dep))).scalar_one_or_none()
            if row is None:
                raise ValueError(f"role '{role.name}' depends on missing role '{dep}'")
            await visit(row)
        in_path.remove(role.name)
        visited.add(role.name)
        ordered.append(role)

    await visit(root)
    return ordered


def _run_ansible(plan: _Plan) -> tuple[int | None, str, list[tuple[str, str]]]:
    """Returns (rc, status, events). Events must be drained inside the tmp context."""
    with tempfile.TemporaryDirectory(prefix="roller-run-") as tmp:
        pdd = Path(tmp)
        _materialise(pdd, plan)
        runner = ansible_runner.run(
            private_data_dir=str(pdd),
            playbook="site.yaml",
            quiet=True,
            envvars={"ANSIBLE_HOST_KEY_CHECKING": "False", "ANSIBLE_FORCE_COLOR": "False"},
        )
        events: list[tuple[str, str]] = []
        for ev in runner.events:
            for line in (ev.get("stdout") or "").rstrip().splitlines():
                events.append(("stdout", line))
        return runner.rc, runner.status, events


def _materialise(pdd: Path, plan: _Plan) -> None:
    host_vars: dict[str, Any] = {
        "ansible_host": plan.hostname,
        "ansible_user": plan.username,
        "ansible_ssh_common_args": "-o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/dev/null",
    }
    if plan.ssh_key:
        key = pdd / "ssh_key"
        key.write_text(plan.ssh_key)
        key.chmod(0o600)
        host_vars["ansible_ssh_private_key_file"] = str(key)
    if plan.password:
        host_vars["ansible_password"] = plan.password

    (pdd / "inventory").mkdir()
    (pdd / "inventory" / "hosts.yaml").write_text(
        yaml.safe_dump({"all": {"hosts": {plan.name: host_vars}}})
    )

    roles_dir = pdd / "project" / "roles"
    roles_dir.mkdir(parents=True)
    for name, tasks_yaml in plan.roles:
        (roles_dir / name / "tasks").mkdir(parents=True)
        (roles_dir / name / "tasks" / "main.yaml").write_text(tasks_yaml)

    (pdd / "project" / "site.yaml").write_text(
        yaml.safe_dump(
            [{"hosts": plan.name, "become": True, "gather_facts": False, "roles": [n for n, _ in plan.roles]}]
        )
    )
