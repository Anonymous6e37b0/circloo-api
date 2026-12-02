from enum import Enum
from typing import Any, Self, final, override

import requests
from pydantic import BaseModel, Field

from .types import Collection, Level, LevelAdvancedInfo, User

GAME_VERSION: float = 999.0
COLLECTIONS_VERSION: float = 2.0

DEVICE_ID: str = "0" # de-facto default
USER_AGENT: str = "circloO API" # courtesy for the server

@final
class API:
    def __init__(self, host: str, *, device_id: str = DEVICE_ID, user_agent: str = USER_AGENT):
        self.host = host
        self.base = f"https://{self.host}/api/"
        self.device_id = device_id
        self.user_agent = user_agent

    def _request(self, endpoint: str, data: dict[str, Any], headers: dict[str, str] | None = None):
        url: str = f"{self.base}{endpoint}"
        req_headers: dict[str, str] = {
            "User-Agent": self.user_agent,
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept-Encoding": "gzip",
            "Connection": "close"
        }
        if headers is not None:
            req_headers.update(headers)
        response = requests.post(url, json=data, headers=req_headers)
        response.raise_for_status()
        return response.json()

    def get_levels_by_id(self, levels: list[Level.ID]) -> list[Level]:
        data = {
            "deviceID": self.device_id,
            "levels": ",".join([str(level) for level in levels])
        }
        response = self._request("GetLevelsById", data)

        ret = [Level(data) for data in response["levels"]]
        if len(ret) != len(levels):
            found = {level.id_ for level in ret}
            missing = [lvl_id for lvl_id in levels if lvl_id not in found]
            raise ValueError(f"Levels with IDs {missing} not found")
        return ret

    def get_level_by_id(self, level: Level.ID) -> Level:
        return self.get_levels_by_id([level])[0]

    def get_level_advanced_info(self, level: Level.ID) -> LevelAdvancedInfo:
        data = {
            "deviceID": self.device_id,
            "level": str(level)
        }
        response = self._request("GetLevelAdvancedInfo", data)
        return LevelAdvancedInfo.model_validate(response)

    class Search:
        @final
        class Query():
            class Sort(Enum):
                Newest = "newest"
                Oldest = "oldest"
                Stars = "stars"
                Plays = "plays"

            class Duration(Enum):
                XS = "xs" # <20s
                Short = "short" # 20-60s
                Medium = "medium" # 60-180s
                Long = "long" # 180-600s
                XL = "xl" # >600s

            class Filter(Enum):
                Highly_Rated = "highly-rated"
                Featured = "featured"
                Recent = "recent"

            @classmethod
            def by_creator(cls, creator: User, sort: Sort = Sort.Newest) -> Self:
                return cls(query=f"Levels by {creator}", sort=sort)

            def __init__(
                self,
                query: str,
                sort: Sort | None = None,
                filter: list[Filter] | None = None,
                duration: Duration | None = None,
            ):
                self.query = query
                self.sort = sort
                self.filter = filter
                self.duration = duration

            @override
            def __str__(self):
                query = [self.query]

                if self.sort is not None:
                    query.append(f"sort:{self.sort.value}")

                filter_ = (self.filter or []) + ([self.duration] if self.duration else [])
                filter_ = [f.value for f in filter_]
                if filter_:
                    query.append(f"filter:{','.join(filter_)}")

                return ' '.join(query)

        class Mode(Enum):
            Featured = "featured"
            Newest = "latest"
            Fresh = "fresh"
            Playlists = "playlists" # not affected by query
            Discover = "discover"
            Yours = "yours"
            Search = "search"

        class Spec(Enum):
            All = 'all'
            Modded = "modded"
            Mod_Queue = 'modQueue'

    class SearchResult(BaseModel):
        levels: list[Level]
        collections: list[Collection]
        has_more: bool = Field(alias="hasMore")
        paging_info: str | None = Field(default=None, alias="pagingInfo")

    def search(self, query: Search.Query, page: int, mode: Search.Mode = Search.Mode.Search, *, limit: int = 10, paging_info: str | None = None) -> SearchResult:
        data: dict[str, Any] = {
            "query": str(query),
            "sortMode": mode.value,
            "page": str(page),
            "pagingInfo": paging_info,
            "version": GAME_VERSION,
            # "cachedLevels": [],
            "deviceID": self.device_id,
            "spec": self.Search.Spec.Modded.value,
            "supportsCollections": COLLECTIONS_VERSION,
            "itemsPerPage": str(limit)
            # recommenderInfo # won't implement for now
        }
        return self.SearchResult.model_validate(self._request("GetLevels", data))

    def daily_level(self) -> Level:
        data: dict[str, Any] = {
            "version": GAME_VERSION,
            "deviceID": self.device_id,
            # recommenderInfo
        }
        return Level(self._request("GetLevelsDaily", data).get("levels")[0])

    class DiscoverResult(BaseModel):
        levels: list[Level]
        has_more: bool = Field(alias="hasMore")
        # next_refresh: float = Field(alias="nextRefresh") # hours until refresh. Instead just use 00:00:00Z

    def discover(self, page: int) -> DiscoverResult:
        data = {
            "page": page,
            "version": GAME_VERSION,
            "deviceID": self.device_id
        }
        return self.DiscoverResult.model_validate(self._request("GetDiscoverLevels", data))