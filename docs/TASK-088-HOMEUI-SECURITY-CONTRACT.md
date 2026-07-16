# TASK-088 HomeUI Security Contract

Release `0.5.16` uses only the native HomeUI extension API contract v1 from
`wb-mqtt-homeui (= 2.238.4)`. The corresponding HomeUI source dependency is the
separate `task-088-contract-v1` commit
`9f423bbb9c2365c6bbfaab414146348264be3dfb`, based on `b6b159ea`.

The browser receives `role`, `contractVersion` and the scoped API client from
HomeUI. It enables mutation controls only when the contract is exactly `1` and
the role is exactly `admin`. `user`, `operator`, missing and unknown roles are
read-only or rejected. There is no standalone HTML bootstrap, DOM/hash
interception, browser credential, hidden password input or second auth runtime.

HomeUI validates the package-owned manifest, exact contract version, method and
path allowlist, and the authenticated session role. It rejects missing, empty
and unknown roles and forwards only normalized role, extension id and contract
version headers. Non-GET requests require `admin` before proxying.

The agent listens only on its Unix socket. It accepts protected API requests
only from UID 0, the packaged `wb-homeui-backend.service` user, and then requires
all three forwarded contract headers. Thus a non-root process with direct socket
access cannot authorize itself by forging headers. Root remains inside the
controller trust boundary. Health is non-sensitive and remains available on the
socket for service supervision. No TCP `:8088` listener exists.

Compatibility is exact rather than monotonic: Debian requires HomeUI `2.238.4`,
and the runtime gate also verifies that version plus the installed
`extension-api-version` marker content `1` and required native extension paths.
An absent marker, other capability version, older package or newer unreviewed
package fails with exit status 78.

Physical acceptance remains separate: install the reviewed HomeUI dependency
and agent package on the approved WB-2606, verify Administrator mutation and
User/Operator read-only behavior through nginx, direct-socket denial as a
non-root account, no public `:8088`, lifecycle remove/reinstall/purge behavior,
and the required responsive screenshot matrix. No physical action is part of
the repository build.
