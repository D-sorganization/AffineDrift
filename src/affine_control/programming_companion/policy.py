"""Allowlist policy for immutable UpstreamDrift provider URLs."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from .errors import AcquisitionError
from .models import COMMIT_PATTERN, ImportRequest

DEFAULT_MAX_PAYLOAD_BYTES = 5_000_000
RAW_OBJECT_TEMPLATE = "https://{host}/{owner}/{repository_name}/{commit}/{path}"
SNAPSHOT_PREFIX_LENGTH = 16
# Main-branch publication uploads `upstreamdrift-companion-<sha>` with 30-day
# retention (UpstreamDrift release.yml). That URL can fetch a still-live
# artifact. It is not a durable lock address: Actions artifacts expire.
# The lock records ConsumerPolicy.committed_snapshot (AffineDrift #4123).
ACTIONS_ARTIFACT_TEMPLATE = (
    "https://{host}/{owner}/{repository_name}/actions/artifacts/"
    "upstreamdrift-companion-{commit}/{path}"
)
DURABLE_SNAPSHOT_TEMPLATE = (
    "https://{host}/{owner}/{repository_name}/data/companion/snapshots/{commit}-{prefix}/{path}"
)


def _split_snapshot_id(snapshot_id: str) -> str:
    """Return the digest prefix of ``<40-hex>-<16-hex>`` or reject the id."""
    commit, separator, prefix = snapshot_id.partition("-")
    prefix_is_hex = len(prefix) == SNAPSHOT_PREFIX_LENGTH and all(
        character in "0123456789abcdef" for character in prefix
    )
    if separator != "-" or COMMIT_PATTERN.fullmatch(commit) is None or not prefix_is_hex:
        raise AcquisitionError("committed snapshot id must be <40-hex>-<16-hex>")
    return prefix


@dataclass(frozen=True)
class ConsumerPolicy:
    """Closed URL and provider boundary for one companion-manifest family."""

    host: str
    owner: str
    repository_name: str
    repository_url: str
    manifest_path: str
    schema_path: str
    schema_id: str
    max_payload_bytes: int = DEFAULT_MAX_PAYLOAD_BYTES
    url_template: str = RAW_OBJECT_TEMPLATE

    @classmethod
    def upstreamdrift(cls) -> ConsumerPolicy:
        """Return the raw-object UpstreamDrift policy (``dist/companion`` in-tree layout)."""
        return cls(
            host="raw.githubusercontent.com",
            owner="D-sorganization",
            repository_name="UpstreamDrift",
            repository_url="https://github.com/D-sorganization/UpstreamDrift",
            manifest_path="dist/companion/manifest.json",
            schema_path="docs/api/contracts/upstreamdrift-companion-v1.schema.json",
            schema_id=("https://upstreamdrift.dev/schemas/upstreamdrift-companion-v1.schema.json"),
        )

    @classmethod
    def upstreamdrift_actions_artifact(cls) -> ConsumerPolicy:
        """Return the 30-day Actions fetch address, not the durable lock URL."""
        return cls(
            host="github.com",
            owner="D-sorganization",
            repository_name="UpstreamDrift",
            repository_url="https://github.com/D-sorganization/UpstreamDrift",
            manifest_path="upstreamdrift-companion.v1.json",
            schema_path="upstreamdrift-companion-v1.schema.json",
            schema_id=("https://upstreamdrift.dev/schemas/upstreamdrift-companion-v1.schema.json"),
            url_template=ACTIONS_ARTIFACT_TEMPLATE,
        )

    @classmethod
    def committed_snapshot(cls, snapshot_id: str) -> ConsumerPolicy:
        """Return the policy whose lock URL is the committed snapshot directory.

        ``repository_url`` stays the UpstreamDrift provider. The URL host path
        is AffineDrift, where the snapshot bytes are committed.
        """
        prefix = _split_snapshot_id(snapshot_id)
        template = DURABLE_SNAPSHOT_TEMPLATE.format(
            host="{host}",
            owner="{owner}",
            repository_name="{repository_name}",
            commit="{commit}",
            prefix=prefix,
            path="{path}",
        )
        return cls(
            host="github.com",
            owner="D-sorganization",
            repository_name="AffineDrift",
            repository_url="https://github.com/D-sorganization/UpstreamDrift",
            manifest_path="manifest.json",
            schema_path="schema.json",
            schema_id=("https://upstreamdrift.dev/schemas/upstreamdrift-companion-v1.schema.json"),
            url_template=template,
        )

    def object_url(self, commit: str, approved_path: str) -> str:
        """Render the one approved URL for a commit and an approved path."""
        if COMMIT_PATTERN.fullmatch(commit) is None:
            raise AcquisitionError("URL authority requires an exact 40-hex commit")
        if approved_path not in {self.manifest_path, self.schema_path}:
            raise AcquisitionError("only the manifest and schema paths are approved")
        return self.url_template.format(
            host=self.host,
            owner=self.owner,
            repository_name=self.repository_name,
            commit=commit,
            path=approved_path,
        )

    def validate(self) -> None:
        """Validate configured bounds before any network or file operation."""
        if self.max_payload_bytes <= 0:
            raise AcquisitionError("payload byte limit must be positive")
        for path in (self.manifest_path, self.schema_path):
            if not path or path.startswith("/") or ".." in path.split("/"):
                raise AcquisitionError(
                    "approved repository paths must be relative and traversal-free"
                )
        if not self.url_template.startswith("https://{host}/") or "{path}" not in self.url_template:
            raise AcquisitionError("URL template must be an https template ending in the path")

    def validate_request(self, request: ImportRequest) -> None:
        """Require exact-commit URLs for the two approved provider paths."""
        self.validate()
        request.validate_digests()
        self.validate_url(request.manifest_url, request.source_commit, self.manifest_path)
        self.validate_url(request.schema_url, request.source_commit, self.schema_path)

    def validate_url(self, url: str, commit: str, approved_path: str) -> None:
        """Reject any URL outside one exact provider object address."""
        if COMMIT_PATTERN.fullmatch(commit) is None:
            raise AcquisitionError("URL authority requires an exact 40-hex commit")
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.hostname != self.host:
            raise AcquisitionError("URL is outside the allowlisted host")
        if parsed.username or parsed.password or parsed.port or parsed.query or parsed.fragment:
            raise AcquisitionError("URL credentials, ports, queries, and fragments are forbidden")
        expected = self.object_url(commit, approved_path)
        if url != expected or "%" in parsed.path or "\\" in parsed.path:
            raise AcquisitionError("URL must use the approved path and exact 40-hex commit")
