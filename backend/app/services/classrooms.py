import json
from hashlib import sha256
from secrets import token_urlsafe
from uuid import uuid4

from app.errors import AppError


def ensure_default_class(connection, scope):
    connection.execute(
        "INSERT INTO classrooms(id, scope, name) SELECT ?, ?, '預設班級'"
        " WHERE NOT EXISTS (SELECT 1 FROM classrooms WHERE id=?)", (scope, scope, scope),
    )


def current_class(connection, actor):
    row = connection.execute(
        "SELECT c.id, c.name FROM classrooms c WHERE c.scope=? AND c.id=COALESCE("
        "(SELECT class_id FROM class_choices WHERE actor_id=?), ?)", (actor.class_id, actor.id, actor.class_id),
    ).fetchone()
    return dict(row) if row else {"id": actor.class_id, "name": "預設班級"}


def scoped_class(connection, actor, class_id):
    row = connection.execute(
        "SELECT id, name FROM classrooms WHERE id=? AND scope=?", (class_id, actor.class_id),
    ).fetchone()
    if row is None:
        raise AppError(403, "CLASS_FORBIDDEN", "目前的教師憑證無法存取這個班級。")
    return dict(row)


def list_classes(connection, actor):
    rows = connection.execute(
        "SELECT c.id, c.name, c.invite_hash IS NOT NULL AS has_invite, COUNT(a.id) AS members"
        " FROM classrooms c LEFT JOIN actors a ON a.class_id=c.scope AND a.role='student'"
        " AND c.id=COALESCE((SELECT class_id FROM class_choices WHERE actor_id=a.id), a.class_id)"
        " WHERE c.scope=? GROUP BY c.id ORDER BY c.id<>c.scope, c.name", (actor.class_id,),
    ).fetchall()
    return [{**dict(row), "has_invite": bool(row["has_invite"])} for row in rows]


def check_name(connection, scope, name, excluded_id=""):
    existing = connection.execute(
        "SELECT 1 FROM classrooms WHERE scope=? AND name=? AND id<>?", (scope, name, excluded_id),
    ).fetchone()
    if existing:
        raise AppError(409, "CLASS_NAME_EXISTS", "這個班級名稱已在使用。")


def join_digest(code):
    return sha256(code.encode()).hexdigest()


def create_class(connection, actor, name):
    check_name(connection, actor.class_id, name)
    class_id, code = "cls_" + uuid4().hex, token_urlsafe(18)
    connection.execute(
        "INSERT INTO classrooms VALUES (?, ?, ?, ?)", (class_id, actor.class_id, name, join_digest(code)),
    )
    return {"id": class_id, "name": name, "invite_code": code}


def rename_class(connection, actor, class_id, name):
    scoped_class(connection, actor, class_id)
    check_name(connection, actor.class_id, name, class_id)
    connection.execute("UPDATE classrooms SET name=? WHERE id=?", (name, class_id))
    return {"id": class_id, "name": name}


def rotate_invite(connection, actor, class_id):
    classroom = scoped_class(connection, actor, class_id)
    code = token_urlsafe(18)
    connection.execute("UPDATE classrooms SET invite_hash=? WHERE id=?", (join_digest(code), class_id))
    return {**classroom, "invite_code": code}


def join_class(connection, actor, code):
    if code is None:
        connection.execute("DELETE FROM class_choices WHERE actor_id=?", (actor.id,))
    else:
        row = connection.execute(
            "SELECT id FROM classrooms WHERE scope=? AND invite_hash=?", (actor.class_id, join_digest(code)),
        ).fetchone()
        if row is None:
            raise AppError(400, "INVITE_INVALID", "加入碼無效或已換發。")
        connection.execute(
            "INSERT INTO class_choices VALUES (?, ?) ON CONFLICT(actor_id) DO UPDATE SET class_id=excluded.class_id",
            (actor.id, row["id"]),
        )
    return current_class(connection, actor)


def write_once(store, actor, request_id, action, fields, operation):
    signature = sha256(json.dumps([action, fields], ensure_ascii=True).encode()).hexdigest()
    with store.connection(write=True) as connection:
        previous = connection.execute(
            "SELECT signature, result FROM classroom_actions WHERE actor_id=? AND request_id=?", (actor.id, str(request_id)),
        ).fetchone()
        if previous:
            if previous["signature"] != signature:
                raise AppError(409, "REQUEST_CONFLICT", "這個請求編號已用於另一項班級操作。")
            return json.loads(previous["result"])
        result = operation(connection, actor, *fields)
        receipt = {name: value for name, value in result.items() if name != "invite_code"}
        connection.execute(
            "INSERT INTO classroom_actions VALUES (?, ?, ?, ?)", (actor.id, str(request_id), signature, json.dumps(receipt)),
        )
        return result
