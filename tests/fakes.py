"""In-memory MongoDB test double supporting Phase 1 indexes and query semantics."""

from copy import deepcopy
from datetime import datetime, timezone
import re
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError


def _normalize_dt(val: Any) -> Any:
    if isinstance(val, datetime) and val.tzinfo is None:
        return val.replace(tzinfo=timezone.utc)
    return val


def _matches(doc: dict[str, Any], query: dict[str, Any]) -> bool:
    for key, cond in query.items():
        if key == "$or":
            if not any(_matches(doc, sub) for sub in cond):
                return False
            continue

        val = doc.get(key)
        if isinstance(cond, dict):
            if "$regex" in cond:
                flags = re.IGNORECASE if "i" in str(cond.get("$options", "")) else 0
                if not isinstance(val, str) or not re.search(cond["$regex"], val, flags):
                    return False
                continue
            for op, target in cond.items():
                if op == "$gt":
                    if val is None or _normalize_dt(val) <= _normalize_dt(target):
                        return False
                elif op == "$gte":
                    if val is None or _normalize_dt(val) < _normalize_dt(target):
                        return False
                elif op == "$lte":
                    if val is None or _normalize_dt(val) > _normalize_dt(target):
                        return False
                elif op == "$ne":
                    if val == target:
                        return False
                elif op == "$type":
                    if target == "string" and not isinstance(val, str):
                        return False
                else:
                    raise ValueError(f"Unsupported operator in fake DB: {op}")
        else:
            if isinstance(val, list):
                if cond not in val:
                    return False
            elif val != cond:
                return False
    return True


class FakeCursor:
    """In-memory cursor supporting sort, skip, and limit."""

    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, key: str, direction: int) -> "FakeCursor":
        reverse = direction < 0
        self._docs.sort(
            key=lambda d: _normalize_dt(d.get(key)) if d.get(key) is not None else "",
            reverse=reverse,
        )
        return self

    def skip(self, count: int) -> "FakeCursor":
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> "FakeCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(deepcopy(self._docs))


class FakeInsertResult:
    def __init__(self, inserted_id: ObjectId) -> None:
        self.inserted_id = inserted_id


class FakeUpdateResult:
    def __init__(self, matched_count: int, modified_count: int) -> None:
        self.matched_count = matched_count
        self.modified_count = modified_count


class FakeCollection:
    """In-memory MongoDB collection with index metadata and unique constraint enforcement."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._docs: list[dict[str, Any]] = []
        self._indexes: dict[str, dict[str, Any]] = {
            "_id_": {"key": [("_id", 1)], "unique": True}
        }

    def create_indexes(self, models: list[Any]) -> list[str]:
        created_names: list[str] = []
        for model in models:
            doc = model.document
            name = doc["name"]
            self._indexes[name] = doc
            created_names.append(name)
        return created_names

    def index_information(self) -> dict[str, dict[str, Any]]:
        return deepcopy(self._indexes)

    def _check_unique_constraints(
        self,
        candidate: dict[str, Any],
        *,
        ignore_id: ObjectId | None = None,
    ) -> None:
        for idx_name, idx_meta in self._indexes.items():
            if not idx_meta.get("unique"):
                continue
            partial = idx_meta.get("partialFilterExpression")
            if partial and not _matches(candidate, partial):
                continue
            raw_key = idx_meta["key"]
            if isinstance(raw_key, dict):
                key_fields = list(raw_key.keys())
            else:
                key_fields = [k for k, _ in raw_key]
            candidate_key = tuple(candidate.get(f) for f in key_fields)
            for existing in self._docs:
                if ignore_id is not None and existing["_id"] == ignore_id:
                    continue
                if partial and not _matches(existing, partial):
                    continue
                if tuple(existing.get(f) for f in key_fields) == candidate_key:
                    raise DuplicateKeyError(f"Duplicate key on index {idx_name}")

    def insert_one(self, document: dict[str, Any], session: Any = None) -> FakeInsertResult:
        doc = deepcopy(document)
        doc.setdefault("_id", ObjectId())
        self._check_unique_constraints(doc)
        self._docs.append(doc)
        return FakeInsertResult(doc["_id"])

    def find_one(self, query: dict[str, Any], session: Any = None) -> dict[str, Any] | None:
        for doc in self._docs:
            if _matches(doc, query):
                return deepcopy(doc)
        return None

    def find(self, query: dict[str, Any] | None = None, session: Any = None) -> FakeCursor:
        q = query or {}
        matched = [deepcopy(doc) for doc in self._docs if _matches(doc, q)]
        return FakeCursor(matched)

    def count_documents(self, query: dict[str, Any] | None = None, session: Any = None) -> int:
        q = query or {}
        return sum(1 for doc in self._docs if _matches(doc, q))

    def _eval_agg_expr(self, expr: Any, doc: dict[str, Any]) -> Any:
        if isinstance(expr, str) and expr.startswith("$"):
            return doc.get(expr[1:])
        if isinstance(expr, dict):
            if "$multiply" in expr:
                vals = [self._eval_agg_expr(x, doc) for x in expr["$multiply"]]
                out = 1.0
                for v in vals:
                    out *= float(v or 0.0)
                return out
            if "$cond" in expr:
                cond_expr, then_expr, else_expr = expr["$cond"]
                return (
                    self._eval_agg_expr(then_expr, doc)
                    if self._eval_agg_cond(cond_expr, doc)
                    else self._eval_agg_expr(else_expr, doc)
                )
            if "$abs" in expr:
                return abs(float(self._eval_agg_expr(expr["$abs"], doc) or 0.0))
        return expr

    def _eval_agg_cond(self, expr: Any, doc: dict[str, Any]) -> bool:
        if isinstance(expr, dict):
            if "$and" in expr:
                return all(self._eval_agg_cond(sub, doc) for sub in expr["$and"])
            if "$eq" in expr:
                a, b = expr["$eq"]
                return self._eval_agg_expr(a, doc) == self._eval_agg_expr(b, doc)
            if "$lte" in expr:
                a, b = expr["$lte"]
                av, bv = self._eval_agg_expr(a, doc), self._eval_agg_expr(b, doc)
                return av is not None and bv is not None and av <= bv
            if "$gt" in expr:
                a, b = expr["$gt"]
                av, bv = self._eval_agg_expr(a, doc), self._eval_agg_expr(b, doc)
                return av is not None and bv is not None and av > bv
        return bool(self._eval_agg_expr(expr, doc))

    def aggregate(self, pipeline: list[dict[str, Any]], session: Any = None) -> list[dict[str, Any]]:
        rows = [deepcopy(doc) for doc in self._docs]
        for stage in pipeline:
            if "$match" in stage:
                rows = [r for r in rows if _matches(r, stage["$match"])]
            elif "$group" in stage:
                spec = stage["$group"]
                id_expr = spec["_id"]
                buckets: dict[Any, dict[str, Any]] = {}
                key_order: list[Any] = []
                for row in rows:
                    if isinstance(id_expr, dict):
                        gid_val = {k: self._eval_agg_expr(v, row) for k, v in id_expr.items()}
                        bucket_key = tuple(sorted((k, repr(v)) for k, v in gid_val.items()))
                    elif id_expr is None:
                        gid_val = None
                        bucket_key = None
                    else:
                        gid_val = self._eval_agg_expr(id_expr, row)
                        bucket_key = (type(gid_val).__name__, repr(gid_val))
                    if bucket_key not in buckets:
                        init: dict[str, Any] = {"_id": gid_val}
                        for field_name, acc in spec.items():
                            if field_name == "_id":
                                continue
                            if "$sum" in acc:
                                init[field_name] = 0.0
                            elif "$addToSet" in acc:
                                init[field_name] = set()
                            elif "$min" in acc or "$max" in acc:
                                init[field_name] = None
                        buckets[bucket_key] = init
                        key_order.append(bucket_key)
                    target = buckets[bucket_key]
                    for field_name, acc in spec.items():
                        if field_name == "_id":
                            continue
                        if "$sum" in acc:
                            val = self._eval_agg_expr(acc["$sum"], row)
                            target[field_name] += float(val or 0.0)
                        elif "$addToSet" in acc:
                            val = self._eval_agg_expr(acc["$addToSet"], row)
                            target[field_name].add(val)
                        elif "$min" in acc:
                            val = self._eval_agg_expr(acc["$min"], row)
                            if val is not None and (target[field_name] is None or val < target[field_name]):
                                target[field_name] = val
                        elif "$max" in acc:
                            val = self._eval_agg_expr(acc["$max"], row)
                            if val is not None and (target[field_name] is None or val > target[field_name]):
                                target[field_name] = val
                rows = []
                for bk in key_order:
                    out = buckets[bk]
                    for fn, fv in list(out.items()):
                        if isinstance(fv, set):
                            out[fn] = list(fv)
                    rows.append(out)
            elif "$sort" in stage:
                for sk, sdir in reversed(list(stage["$sort"].items())):
                    rows.sort(
                        key=lambda r: _normalize_dt(r.get(sk)) if r.get(sk) is not None else "",
                        reverse=sdir < 0,
                    )
            elif "$skip" in stage:
                rows = rows[int(stage["$skip"]):]
            elif "$limit" in stage:
                rows = rows[:int(stage["$limit"])]
            else:
                raise ValueError(f"Unsupported aggregation stage in fake DB: {list(stage.keys())}")
        return rows

    def find_one_and_update(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
        *,
        return_document: ReturnDocument = ReturnDocument.BEFORE,
        session: Any = None,
    ) -> dict[str, Any] | None:
        for idx, doc in enumerate(self._docs):
            if _matches(doc, query):
                before = deepcopy(doc)
                updated = deepcopy(doc)
                if "$set" in update:
                    updated.update(deepcopy(update["$set"]))
                if "$inc" in update:
                    for inc_k, inc_v in update["$inc"].items():
                        updated[inc_k] = round(float(updated.get(inc_k, 0)) + float(inc_v), 6)
                self._check_unique_constraints(updated, ignore_id=doc["_id"])
                self._docs[idx] = updated
                return deepcopy(updated) if return_document == ReturnDocument.AFTER else before
        return None

    def delete_one(self, query: dict[str, Any], session: Any = None) -> None:
        for idx, doc in enumerate(self._docs):
            if _matches(doc, query):
                self._docs.pop(idx)
                return

    def delete_many(self, query: dict[str, Any], session: Any = None) -> Any:
        from types import SimpleNamespace

        kept = [doc for doc in self._docs if not _matches(doc, query)]
        deleted = len(self._docs) - len(kept)
        self._docs = kept
        return SimpleNamespace(deleted_count=deleted)

    def update_one(self, query: dict[str, Any], update: dict[str, Any], session: Any = None) -> FakeUpdateResult:
        for idx, doc in enumerate(self._docs):
            if _matches(doc, query):
                updated = deepcopy(doc)
                if "$set" in update:
                    updated.update(deepcopy(update["$set"]))
                if "$inc" in update:
                    for inc_k, inc_v in update["$inc"].items():
                        updated[inc_k] = round(float(updated.get(inc_k, 0)) + float(inc_v), 6)
                self._check_unique_constraints(updated, ignore_id=doc["_id"])
                self._docs[idx] = updated
                return FakeUpdateResult(1, 1)
        return FakeUpdateResult(0, 0)

    def update_many(self, query: dict[str, Any], update: dict[str, Any]) -> FakeUpdateResult:
        modified = 0
        for idx, doc in enumerate(self._docs):
            if _matches(doc, query):
                updated = deepcopy(doc)
                if "$set" in update:
                    updated.update(deepcopy(update["$set"]))
                if "$inc" in update:
                    for inc_k, inc_v in update["$inc"].items():
                        updated[inc_k] = round(float(updated.get(inc_k, 0)) + float(inc_v), 6)
                self._check_unique_constraints(updated, ignore_id=doc["_id"])
                self._docs[idx] = updated
                modified += 1
        return FakeUpdateResult(modified, modified)


class FakeDatabase:
    """In-memory MongoDB database test double."""

    def __init__(self, name: str = "dairymitra_test_db") -> None:
        self.name = name
        self._collections: dict[str, FakeCollection] = {}
        self.ping_ok = True

    def list_collection_names(self) -> list[str]:
        return list(self._collections.keys())

    def create_collection(self, name: str) -> FakeCollection:
        if name not in self._collections:
            self._collections[name] = FakeCollection(name)
        return self._collections[name]

    def __getitem__(self, name: str) -> FakeCollection:
        return self.create_collection(name)

    def command(self, cmd: str) -> dict[str, Any]:
        if cmd == "ping":
            return {"ok": 1 if self.ping_ok else 0}
        raise ValueError(f"Unsupported fake command: {cmd}")
