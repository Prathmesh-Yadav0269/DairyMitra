#!/usr/bin/env bash
# Initializes single-node replica set rs0 and creates least-privilege DairyMitra app user.
# Invoked automatically by mongo-init service using env vars from local .env.
set -euo pipefail

MONGO_HOST="${MONGO_HOST:-mongodb:27017}"
MONGO_RS_ADVERTISED_HOST="${MONGO_RS_ADVERTISED_HOST:-127.0.0.1:27017}"
URI="mongodb://${MONGO_HOST}/admin?directConnection=true"

echo "Waiting for MongoDB root authentication on ${MONGO_HOST}..."
for i in $(seq 1 30); do
  if mongosh "${URI}" --quiet \
    --username "${MONGO_INITDB_ROOT_USERNAME}" \
    --password "${MONGO_INITDB_ROOT_PASSWORD}" \
    --authenticationDatabase admin \
    --eval "db.adminCommand('ping').ok" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

echo "Ensuring replica set rs0 is initiated..."
mongosh "${URI}" --quiet \
  --username "${MONGO_INITDB_ROOT_USERNAME}" \
  --password "${MONGO_INITDB_ROOT_PASSWORD}" \
  --authenticationDatabase admin \
  --eval "
    try {
      const st = rs.status();
      print('RS_ALREADY_INIT: ' + st.set);
    } catch (e) {
      rs.initiate({ _id: 'rs0', members: [{ _id: 0, host: '${MONGO_RS_ADVERTISED_HOST}' }] });
      print('RS_INITIATED');
    }
  "

echo "Waiting for PRIMARY election..."
for i in $(seq 1 30); do
  IS_PRIMARY=$(mongosh "${URI}" --quiet \
    --username "${MONGO_INITDB_ROOT_USERNAME}" \
    --password "${MONGO_INITDB_ROOT_PASSWORD}" \
    --authenticationDatabase admin \
    --eval "Boolean(db.hello().isWritablePrimary)" 2>/dev/null || echo "false")
  if [ "${IS_PRIMARY}" = "true" ]; then
    echo "RS_PRIMARY_READY=true"
    break
  fi
  sleep 1
done

echo "Ensuring least-privilege application user exists..."
mongosh "${URI}" --quiet \
  --username "${MONGO_INITDB_ROOT_USERNAME}" \
  --password "${MONGO_INITDB_ROOT_PASSWORD}" \
  --authenticationDatabase admin \
  --eval "
    const adminDb = db.getSiblingDB('admin');
    const existing = adminDb.getUser('${MONGO_APP_USER}');
    if (!existing) {
      adminDb.createUser({
        user: '${MONGO_APP_USER}',
        pwd: '${MONGO_APP_PASS}',
        roles: [
          { role: 'readWrite', db: 'dairymitra_db' },
          { role: 'readWrite', db: 'dairymitra_demo_db' }
        ]
      });
      print('APP_USER_CREATED');
    } else {
      print('APP_USER_EXISTS');
    }
  "
