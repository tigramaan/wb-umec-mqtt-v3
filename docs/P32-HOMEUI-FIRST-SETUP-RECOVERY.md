# P32 HomeUI first-setup recovery

Release `0.5.21` locks to `wb-mqtt-homeui (= 2.238.5)`.

HomeUI `2.238.4` treated the backend's no-users `404` as an unknown
authentication failure. The protected root loader then had no authenticated
state and the application rendered a blank page. HomeUI `2.238.5` restores the
upstream no-users contract: the frontend enters first-setup mode with a local
Administrator presentation role and `areUsersConfigured=false`.

This does not relax the native extension boundary. The backend extension proxy
still requires a verified HomeUI session and returns `401` when the session is
absent, including while the controller has no configured HomeUI users. A user
must finish the stock HomeUI administrator setup before changing UMEC settings.

Regression coverage verifies the no-users frontend state, non-404 fail-closed
behavior, missing-session extension denial, exact HomeUI dependency, runtime
compatibility gate and Debian package resolution.
