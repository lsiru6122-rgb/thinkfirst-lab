import json
from dataclasses import asdict, dataclass

from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from app.errors import AppError

# SQLite holds the durable snapshot and event log. Its write lock is held for this
# call, so an expired Redis key or an interrupted SQL commit can be rehydrated safely.
TRANSITION = """
local saved = cjson.decode(ARGV[1])
local cached = redis.call('GET', KEYS[1])
local state = cached and cjson.decode(cached) or saved
for name, value in pairs(saved) do
    if state[name] ~= value then state = saved; break end
end
local action, value = ARGV[2], ARGV[3]
local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000 + math.floor(tonumber(clock[2]) / 1000)
local function denied(code, retry)
    return cjson.encode({error=code, retry=retry or 0})
end
if action == 'hint' then
    if state.prediction_id ~= '' then return denied('HINT_EXISTS') end
    state.prediction_id = value
elseif action == 'verify' then
    if state.prediction_id == '' or state.prediction_id ~= value or state.verified then
        return denied('PREDICTION_NOT_CURRENT')
    end
    if state.cooldown_until > now then
        return denied('COOLDOWN', math.ceil((state.cooldown_until - now) / 1000))
    end
    state.verified = ARGV[4] == '1'
    state.cooldown_until = state.verified and 0 or now + 15000
elseif action == 'advance' then
    if tonumber(value) ~= state.version then return denied('TUTOR_VERSION_CONFLICT') end
    if not state.verified or state.stage >= 3 then return denied('STAGE_LOCKED') end
    state.stage = state.stage + 1
    state.verified = false
    state.prediction_id = ''
    state.cooldown_until = 0
else
    return denied('INVALID_TRANSITION')
end
state.version = state.version + 1
redis.call('SET', KEYS[1], cjson.encode(state), 'EX', 604800)
return cjson.encode({state=state})
"""


@dataclass(frozen=True)
class GateState:
    stage: int = 1
    version: int = 0
    prediction_id: str = ""
    verified: bool = False
    cooldown_until: int = 0


class RedisGate:
    def __init__(self, url: str):
        self.connection = Redis.from_url(
            url, socket_connect_timeout=0.7, socket_timeout=0.7, retry=Retry(NoBackoff(), 0),
        ) if url else None
        self.transition = self.connection.register_script(TRANSITION) if self.connection else None

    def ready(self):
        try:
            if self.connection is None or not self.connection.ping():
                raise self.unavailable()
        except RedisError as error:
            raise self.unavailable() from error

    @staticmethod
    def unavailable():
        return AppError(503, "TUTOR_UNAVAILABLE", "提示狀態服務暫時無法使用，原進度已保留。")

    def apply(self, session_id, before: GateState, action, value, correct=False) -> GateState:
        if self.transition is None:
            raise self.unavailable()
        try:
            result = json.loads(self.transition(
                keys=[f"thinkfirst:tutor:{session_id}"],
                args=[json.dumps(asdict(before)), action, str(value), int(correct)],
            ))
        except (RedisError, ValueError, TypeError) as error:
            raise self.unavailable() from error
        if result.get("error") == "COOLDOWN":
            raise AppError(429, "PREDICTION_COOLDOWN", "請等候倒數結束後再驗證。", {"Retry-After": str(result["retry"])})
        if result.get("error"):
            message = "請先完成本階段的輸出預測。" if result["error"] == "STAGE_LOCKED" else "提示進度已變更，請重新取得目前狀態。"
            raise AppError(409, result["error"], message)
        return GateState(**result["state"])
