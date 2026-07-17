# P33 HomeUI no-users extension authorization

Release `0.5.22` locks to `wb-mqtt-homeui (= 2.238.6)`.

HomeUI already treats a controller with no configured local users as an open
Administrator setup environment. Version `2.238.5` restored that frontend but
the native extension proxy still required a session, so the UMEC page loaded
while its `config`, `status` and `modules` requests returned `401`.

Version `2.238.6` resolves the extension role inside the trusted HomeUI backend:

- an authenticated session takes precedence;
- otherwise a configured autologin user's role is used;
- otherwise an empty HomeUI user database receives the same Administrator role
  already used by the stock `auth_check` boundary;
- configured users without a session or autologin remain unauthorized.

The browser cannot select this role. `Wb-User-Type` and other client-supplied
role headers are ignored by the extension proxy. Tests cover every resolution
branch, forged headers, insufficient write roles and missing authorization.
