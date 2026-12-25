#!/usr/bin/env bash
# Initializes single-node replica set rs0 and creates least-privilege DairyMitra app user.
# Invoked automatically by MongoDB Docker entrypoint using env vars from local .env.
set -euo pipefail

mongosh --quiet --username "${MONGO_INITDB_ROOT_USERNAME}" --password "${MONGO_INITDB_ROOT_PASSWORD}" --authenticationDatabase admin <<EOF
try {
  rs.status();
} catch (e) {
  rs.initiate({ _id: "rs0", members: [{ _id: 0, host: "127.0.0.1:27017" }] });
}
db = db.getSiblingDB("admin");
if (!db.getUser("${MONGO_APP_USER}")) {
  db.createUser({
    user: "${MONGO_APP_USER}",
    pwd: "${MONGO_APP_PASS}",
    roles: [
      { role: "readWrite", db: "dairymitra_db" },
      { role: "readWrite", db: "dairymitra_demo_db" }
    ]
  });
}
EOF
