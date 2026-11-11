import re
from collections.abc import Generator
from datetime import date, datetime
from enum import Enum
from typing import TYPE_CHECKING, Annotated, Any, ClassVar, final, overload, override

from PIL import Image
from pydantic import (
    UUID4,
    AfterValidator,
    Base64Encoder,
    BaseModel,
    BeforeValidator,
    Field,
    GetCoreSchemaHandler,
    ValidationInfo,
    model_validator,
)
from pydantic_core import core_schema

from .helpers import Flag, use_schema

if TYPE_CHECKING:
    from .api import API  # noqa: F401

@use_schema(core_schema.str_schema())
class User(str):
    pass

@final
@use_schema(core_schema.int_schema(ge=0, le=0xFFFFFF))
class Color(int):
    @override
    def __repr__(self) -> str:
        return hex(self)


class LevelAdvancedInfo(BaseModel):
    class Record(BaseModel):
        user: User = Field(alias="name")
        score: Level.Frames
        is_you: bool = Field(alias="isYou")

    level_id: Level.ID = Field(alias="id")
    leaderboard: list[Record]
    creator_description: str = Field(alias="creatorDescription")
    creator_personal_url: str = Field(alias="creatorPersonalURL")


class Level():
    _data: _Data
    raw: dict[str, Any]

    def __init__(self, data: dict[str, Any]):
        data = data.copy()

        # old levels used null instead of an empty string for unset walkthroughs or descriptions
        data["walkthroughLink"] = data["walkthroughLink"] or ""
        data["description"] = data["description"] or ""

        self.raw = data
        self._data = self._Data.model_validate(data)

    class _Data(BaseModel):
        @staticmethod
        def _validate_global_record(v: int | None) -> int | None:
            # the API returns 32-bit int max for levels with no global record
            if v == 0x7FFFFFFF:
                return None
            return v

        additional_info: Level.AdditionalInfo = Field(alias="additionalInfo")
        global_record: Annotated[Level.Frames | None, AfterValidator(_validate_global_record)] = Field(alias="bestScore", ge=0, lt=0x80000000)
        # best_score_log: None = Field(alias="bestScoreLog") # unused?
        color: Color
        content: Annotated[Level.Data | None, BeforeValidator(lambda v: None if v == "please-request" else v)]
        creation_time: datetime = Field(alias="creationTime")
        creator: User
        description: str
        # device_id: str = Field(alias="deviceID") # unused?
        featured: bool
        id_: Level.ID = Field(alias="id")
        thumbnail: Level.Thumbnail = Field(alias="imageURI")
        moderation_status: Level.ModerationStatus = Field(alias="moderationStatus")
        name: str
        finishers: int = Field(alias="plays")
        players: int = Field(alias="starts")
        completions: int = Field(alias="totalCompletions")
        global_playtime: Level.Frames = Field(alias="totalPlayTime", ge=0)
        global_playtime_players: int = Field(alias="totalPlayTimePeople")
        stars: int = Field(alias="upvotes")
        version: Level.Version
        walkthrough_link: str = Field(alias="walkthroughLink")

    class AdditionalInfo(BaseModel):
        _kv_re: ClassVar[re.Pattern[str]] = re.compile(r"^([^=]+)(?:=(.*))?$")

        @staticmethod
        def _parse_daily_identifier(v: Any):
            return datetime.strptime(v, "%d%m%Y").date()

        leaderboard: int | None = Field(None, ge=1, le=5)
        tag: str | None = Field(None, min_length=1)
        daily: Flag = False
        daily_identifier: Annotated[date | None, BeforeValidator(_parse_daily_identifier)] = None
        daily_completions: int | None = Field(None, ge=0)

        @model_validator(mode='before')
        def parse_info(cls, data: list[str]) -> dict[str, str | None]:
            ret: dict[str, str | None] = {}
            for str_ in data:
                if not (m := cls._kv_re.match(str_)):
                    raise ValueError(f"invalid additional info string: {str_}")
                ret[m.group(1)] = m.group(2)
            return ret

    @final
    @use_schema(core_schema.uuid_schema(version=4))
    class ID(UUID4):
        pass

    @final
    @use_schema(core_schema.str_schema())
    class Data(str):
        pass

    class Thumbnail(Image.Image):
        @classmethod
        def __get_validators__(cls) -> Generator[Any, None, None]:
            yield cls._validate

        @classmethod
        def _validate(cls, v: Any, _info: ValidationInfo) -> Level.Thumbnail:
            if not isinstance(v, str):
                raise TypeError("string required")
            data = Base64Encoder.decode(v.lstrip("base64:").encode('ascii'))
            image = cls()
            image.frombytes(data)
            image.verify()
            return image

    @final
    @use_schema(core_schema.int_schema())
    class Frames(int):
        @property
        def seconds(self) -> float:
            return self / 60

    class ModerationStatus(Enum):
        Unmodded = 0
        Modded = 1
        Rejected = 2
        Limited_Visibility = 3

    @use_schema(core_schema.int_schema(ge=0))
    class Version(int):
        pass

    def advanced_info(self, api: API) -> LevelAdvancedInfo:
        return api.get_level_advanced_info(self.id_)

    @property
    def additional_info(self) -> AdditionalInfo:
        return self._data.additional_info

    @property
    def global_record(self) -> Frames | None:
        return self._data.global_record

    @property
    def color(self) -> Color:
        return self._data.color

    @overload
    def content(self) -> Data | None: ...

    @overload
    def content(self, api: API) -> Data: ...

    def content(self, api: API | None = None):
        if self._data.content is not None:
            return self._data.content
        if api is None:
            return None
        level = api.get_level_by_id(self.id_)
        return level.content()

    @property
    def creation_time(self) -> datetime:
        return self._data.creation_time

    @property
    def creator(self) -> User:
        return self._data.creator

    @property
    def description(self) -> str:
        return self._data.description

    @property
    def featured(self) -> bool:
        return self._data.featured

    @property
    def id_(self) -> ID:
        return self._data.id_

    @property
    def thumbnail(self) -> Thumbnail:
        return self._data.thumbnail

    @property
    def moderation_status(self) -> ModerationStatus:
        return self._data.moderation_status

    @property
    def name(self) -> str:
        return self._data.name

    @property
    def finishers(self) -> int:
        return self._data.finishers

    @property
    def players(self) -> int:
        return self._data.players

    @property
    def completions(self) -> int:
        return self._data.completions

    @property
    def global_playtime(self) -> Frames:
        return self._data.global_playtime

    @property
    def global_playtime_players(self) -> int:
        return self._data.global_playtime_players

    @property
    def average_time(self) -> float | None:
        if self.global_playtime_players == 0:
            return None
        return ((self.global_playtime * 100) // (60 * self.global_playtime_players)) / 100

    @property
    def stars(self) -> int:
        return self._data.stars

    @property
    def version(self) -> Version:
        return self._data.version

    @property
    def walkthrough_link(self) -> str:
        return self._data.walkthrough_link

    # bit of a hack to make pydantic work with this class
    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        source_type: type,
        handler: GetCoreSchemaHandler,
    ):
        dict_schema = handler.generate_schema(dict[str, Any])

        def build_level(data: dict[str, Any]) -> Level:
            return cls(data)

        return core_schema.no_info_after_validator_function(build_level, dict_schema)

class Collection(BaseModel):
    class Special(Enum):
        Discover_Daily = "SPEC:DISCOVER"
        Starred = "SPEC:STARRED"
        Finished = "SPEC:PLAYED"
        Started = "SPEC:STARTED"

    @staticmethod
    def _check_special(v: list[Special]) -> list[Special]:
        if len(v) != 1:
            raise ValueError(f"expected exactly one value, got {v!r}")
        return v

    name: str
    description: str
    # image_uri: str # unused?
    color: Color
    levels: Annotated[list[Special], AfterValidator(_check_special)] | list[Level.ID]