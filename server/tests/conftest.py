"""Fixtures communes : application de test branchée sur des doublures."""

from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.deps import Container
from app.core.config import Settings
from app.core.rate_limit import RateLimiter
from app.main import create_app
from app.realtime.hub import ConnectionHub
from app.realtime.tickets import TicketStore
from app.services.account import AccountService
from app.services.account_closure import AccountClosureService
from app.services.account_portrait import AccountPortraitService
from app.services.auth import AuthService
from app.services.awakening import AwakeningService
from app.services.character_access import CharacterAccess
from app.services.characters import CharacterService
from app.services.chat import ChatService
from app.services.dice import DiceService
from app.services.game_folders import GameFolderService
from app.services.games import GameService
from app.services.gif_search import GifSearchService
from app.services.google_auth import GoogleAuthService
from app.services.google_link import GoogleLinkService
from app.services.image_table import ImageTableService
from app.services.images import ImageService
from app.services.initiative import InitiativeService
from app.services.music import MusicService
from app.services.music_catalog import MusicCatalog
from app.services.music_suggestions import MusicSuggestionService
from app.services.npcs import NpcService
from app.services.owner_check import OwnerCheck
from app.services.players import PlayerService
from app.services.playlists import PlaylistService
from app.services.portraits import PortraitFiles, PortraitService
from app.services.private_threads import PrivateThreadService
from app.services.recording import RecordingService
from app.services.reports import ReportService
from app.services.resources import ResourceService
from app.services.roll_costs import RollCosts
from app.services.sheet_items import SheetItemService
from app.services.shown_portraits import ShownPortraits
from app.services.table import TableService
from tests.fake_account_closure import FakeAccountClosureStore
from tests.fake_characters import FakeCharacterStore
from tests.fake_dice import ScriptedDice
from tests.fake_games import FakeGameStore, FakeNow, FakeSpeechStore, FakeTranscriber
from tests.fake_images import FakeFileStorage, FakeImageStore
from tests.fake_music import (
    FakeClock,
    FakeMusicSource,
    FakePlaylistStore,
    FakeSuggestionSource,
)
from tests.fake_npcs import FakeNpcStore
from tests.fake_players import FakePlayerStore
from tests.fake_private_threads import FakePrivateThreadStore
from tests.fake_reports import FakeGameFolderStore, FakeReportStore, FakeWriter
from tests.fake_resources import FakeResourceStore
from tests.fakes import (
    FakeAccountStore,
    FakeGifSource,
    FakeIdentityProvider,
    FakeMessageStore,
    FakeTokenVerifier,
)

ORIGIN = "http://localhost:3000"
PASSWORD = "chasseur-2026"


@dataclass
class TestContext:
    """Regroupe le client HTTP de test et les doublures qu'il utilise."""

    __test__ = False

    client: TestClient
    accounts: FakeAccountStore
    identity: FakeIdentityProvider
    auth_service: AuthService
    characters: FakeCharacterStore
    images: FakeImageStore
    storage: FakeFileStorage
    dice: ScriptedDice
    music: FakeMusicSource
    clock: FakeClock
    games: FakeGameStore
    now: FakeNow
    speech: FakeSpeechStore
    reports: FakeReportStore
    writer: FakeWriter
    transcriber: FakeTranscriber


@pytest.fixture
def settings() -> Settings:
    return Settings(
        environment="development",
        supabase_url="https://example.supabase.co",
        supabase_publishable_key="publishable",
        supabase_secret_key=SecretStr("secret"),
        database_url=SecretStr("postgresql://unused"),
        allowed_origins=[ORIGIN],
        gm_access_path="mj-test",
        youtube_api_key=SecretStr(""),
        _env_file=None,
    )


@pytest.fixture
def ctx(settings: Settings) -> Iterator[TestContext]:
    accounts = FakeAccountStore()
    identity = FakeIdentityProvider()
    accounts.identity = identity
    owner_check = OwnerCheck(accounts, identity)
    hub = ConnectionHub()
    characters = FakeCharacterStore(accounts)
    resources = FakeResourceStore(characters)
    table_service = TableService(accounts, characters, hub)
    access = CharacterAccess(characters, accounts, hub, table_service.refresh)
    images = FakeImageStore()
    storage = FakeFileStorage()
    portrait_files = PortraitFiles(storage)
    auth_service = AuthService(
        accounts, identity, settings.technical_email_domain, gm_access_path="mj-test"
    )
    messages = FakeMessageStore(accounts)
    chat_service = ChatService(messages, hub)
    initiative_service = InitiativeService(hub)
    dice = ScriptedDice()
    music = FakeMusicSource()
    clock = FakeClock()
    games = FakeGameStore()
    now = FakeNow()
    speech = FakeSpeechStore()
    transcriber = FakeTranscriber()
    reports = FakeReportStore(games, speech, accounts)
    writer = FakeWriter()
    report_service = ReportService(
        reports, writer, accounts, hub, now, last_clips_seconds=0, retry_seconds=(0,)
    )
    shown_portraits = ShownPortraits()
    container = Container(
        settings=settings,
        auth_service=auth_service,
        account_service=AccountService(accounts, identity, owner_check, table_service, hub),
        account_portrait_service=AccountPortraitService(
            characters, accounts, portrait_files, table_service, hub
        ),
        account_closure_service=AccountClosureService(
            FakeAccountClosureStore(accounts, characters, messages),
            messages,
            identity,
            owner_check,
            table_service,
            hub,
            portrait_files,
        ),
        google_auth_service=GoogleAuthService(
            accounts, identity, f"{ORIGIN}/api/auth/google/callback", gm_access_path="mj-test"
        ),
        google_link_service=GoogleLinkService(
            accounts, identity, owner_check, f"{ORIGIN}/api/auth/google/callback"
        ),
        token_verifier=FakeTokenVerifier(identity),
        rate_limiter=RateLimiter(),
        chat_service=chat_service,
        private_thread_service=PrivateThreadService(FakePrivateThreadStore(messages, accounts)),
        table_service=table_service,
        game_service=GameService(games, table_service, hub, report_service, now),
        recording_service=RecordingService(games, speech, transcriber, table_service, now),
        report_service=report_service,
        game_folder_service=GameFolderService(FakeGameFolderStore(reports), report_service.notify),
        hub=hub,
        tickets=TicketStore(),
        character_service=CharacterService(characters, characters, access, portrait_files),
        portrait_service=PortraitService(
            characters, characters, storage, portrait_files, access, shown_portraits
        ),
        sheet_item_service=SheetItemService(characters, access),
        resource_service=ResourceService(resources, access),
        player_service=PlayerService(FakePlayerStore(accounts, characters), table_service),
        awakening_service=AwakeningService(characters, access),
        image_service=ImageService(images, storage, hub),
        image_table_service=ImageTableService(images, storage, hub),
        npc_service=NpcService(FakeNpcStore(characters), characters, access, hub, portrait_files),
        dice_service=DiceService(
            access,
            RollCosts(access, characters, resources),
            hub,
            chat_service,
            roll_die=dice.roll,
            shown_portraits=shown_portraits,
            clock=clock,
            initiative=initiative_service,
        ),
        music_catalog=MusicCatalog(music),
        initiative_service=initiative_service,
        gif_search=GifSearchService(FakeGifSource()),
        music_suggestions=MusicSuggestionService(FakeSuggestionSource()),
        music_service=MusicService(hub, clock, shuffle=lambda tracks: tracks.reverse()),
        playlist_service=PlaylistService(FakePlaylistStore(), hub),
    )
    with TestClient(create_app(settings, container), headers={"Origin": ORIGIN}) as client:
        yield TestContext(
            client,
            accounts,
            identity,
            auth_service,
            characters,
            images,
            storage,
            dice,
            music,
            clock,
            games,
            now,
            speech,
            reports,
            writer,
            transcriber,
        )
