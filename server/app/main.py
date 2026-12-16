"""Point d'entrée du serveur : assemblage de l'application FastAPI.

Lancement en développement : ``uvicorn app.main:create_app --factory --reload``.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    account,
    auth,
    characters,
    chat,
    dice,
    game_folders,
    games,
    google_auth,
    health,
    images,
    initiative,
    music,
    npcs,
    players,
    playlists,
    portraits,
    realtime,
    reports,
    resources,
    sheet_items,
)
from app.api.deps import Container
from app.api.google_auth import google_callback_url
from app.core.config import Settings, get_settings
from app.core.database import create_pool
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import register_middlewares
from app.core.rate_limit import RateLimiter
from app.core.security import SupabaseTokenVerifier
from app.gateways.gemini import GeminiGateway
from app.gateways.gemini_speech import GeminiSpeechGateway
from app.gateways.giphy import GiphyGateway
from app.gateways.groq import GroqGateway
from app.gateways.itunes import ItunesGateway
from app.gateways.supabase_auth import SupabaseAuthGateway
from app.gateways.supabase_storage import SupabaseStorageGateway
from app.gateways.youtube import YouTubeGateway
from app.realtime import endpoint as realtime_endpoint
from app.realtime.hub import ConnectionHub
from app.realtime.tickets import TicketStore
from app.repositories.account_closure import PgAccountClosureRepository
from app.repositories.accounts import PgAccountRepository
from app.repositories.characters import PgCharacterRepository
from app.repositories.chat import PgChatRepository
from app.repositories.game_folders import PgGameFolderRepository
from app.repositories.games import PgGameRepository
from app.repositories.images import PgImageRepository
from app.repositories.npcs import PgNpcRepository
from app.repositories.players import PgPlayerRepository
from app.repositories.playlists import PgPlaylistRepository
from app.repositories.portraits import PgPortraitRepository
from app.repositories.private_threads import PgPrivateThreadRepository
from app.repositories.reports import PgReportRepository
from app.repositories.resources import PgResourceRepository
from app.repositories.sheet_items import PgSheetItemRepository
from app.repositories.speech import PgSpeechRepository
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
from app.services.transcription import RelayTranscriber

# Relance de secours, si le lanceur a quitté la table : son écran relance de
# lui-même quelques secondes après avoir montré les dés, même si d'autres jets
# passent avant le sien.
_AUTO_REROLL_SECONDS = 60.0


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    """Construit l'application.

    Args:
        settings: configuration ; lue dans l'environnement si elle est omise.
        container: services déjà construits. Fourni par les tests pour
            remplacer la base et le fournisseur d'identité ; en exécution
            normale, les services réels sont créés au démarrage.
    """
    settings = settings or get_settings()
    configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if container is not None:
            app.state.container = container
            yield
            return
        pool = await create_pool(settings)
        accounts = PgAccountRepository(pool)
        hub = ConnectionHub()
        character_repository = PgCharacterRepository(pool)
        item_repository = PgSheetItemRepository(pool)
        resource_repository = PgResourceRepository(pool)
        portrait_repository = PgPortraitRepository(pool)
        shown_portraits = ShownPortraits()
        table_service = TableService(accounts, character_repository, hub)
        access = CharacterAccess(character_repository, accounts, hub, table_service.refresh)
        image_repository = PgImageRepository(pool)
        async with httpx.AsyncClient() as http_client:
            storage = SupabaseStorageGateway(settings, http_client)
            portrait_files = PortraitFiles(storage)
            identity = SupabaseAuthGateway(settings, http_client)
            owner_check = OwnerCheck(accounts, identity)
            chat_repository = PgChatRepository(pool)
            game_repository = PgGameRepository(pool)
            report_service = ReportService(
                PgReportRepository(pool), GeminiGateway(settings, http_client), accounts, hub
            )
            chat_service = ChatService(chat_repository, hub)
            music_service = MusicService(hub)
            initiative_service = InitiativeService(hub)
            app.state.container = Container(
                settings=settings,
                auth_service=AuthService(
                    accounts=accounts,
                    identity=identity,
                    technical_email_domain=settings.technical_email_domain,
                    gm_access_path=settings.gm_access_path,
                ),
                account_service=AccountService(accounts, identity, owner_check, table_service, hub),
                account_portrait_service=AccountPortraitService(
                    portrait_repository, accounts, portrait_files, table_service, hub
                ),
                account_closure_service=AccountClosureService(
                    PgAccountClosureRepository(pool),
                    chat_repository,
                    identity,
                    owner_check,
                    table_service,
                    hub,
                    portrait_files,
                ),
                google_auth_service=GoogleAuthService(
                    accounts=accounts,
                    identity=identity,
                    redirect_url=google_callback_url(settings),
                    gm_access_path=settings.gm_access_path,
                ),
                google_link_service=GoogleLinkService(
                    accounts, identity, owner_check, google_callback_url(settings)
                ),
                token_verifier=SupabaseTokenVerifier(settings.supabase_url),
                rate_limiter=RateLimiter(),
                chat_service=chat_service,
                private_thread_service=PrivateThreadService(PgPrivateThreadRepository(pool)),
                table_service=table_service,
                game_service=GameService(game_repository, table_service, hub, report_service),
                recording_service=RecordingService(
                    game_repository,
                    PgSpeechRepository(pool),
                    RelayTranscriber(
                        [
                            GeminiSpeechGateway(settings, http_client),
                            GroqGateway(settings, http_client),
                        ]
                    ),
                    table_service,
                ),
                report_service=report_service,
                game_folder_service=GameFolderService(
                    PgGameFolderRepository(pool), report_service.notify
                ),
                hub=hub,
                tickets=TicketStore(),
                character_service=CharacterService(
                    character_repository, item_repository, access, portrait_files
                ),
                portrait_service=PortraitService(
                    portrait_repository,
                    item_repository,
                    storage,
                    portrait_files,
                    access,
                    shown_portraits,
                ),
                sheet_item_service=SheetItemService(item_repository, access),
                resource_service=ResourceService(resource_repository, access),
                player_service=PlayerService(PgPlayerRepository(pool), table_service),
                awakening_service=AwakeningService(character_repository, access),
                image_service=ImageService(image_repository, storage, hub),
                image_table_service=ImageTableService(image_repository, storage, hub),
                npc_service=NpcService(
                    PgNpcRepository(pool), character_repository, access, hub, portrait_files
                ),
                dice_service=DiceService(
                    access,
                    RollCosts(access, character_repository, resource_repository),
                    hub,
                    chat_service,
                    auto_reroll_seconds=_AUTO_REROLL_SECONDS,
                    shown_portraits=shown_portraits,
                    initiative=initiative_service,
                ),
                music_catalog=MusicCatalog(YouTubeGateway(settings, http_client)),
                initiative_service=initiative_service,
                gif_search=GifSearchService(GiphyGateway(settings, http_client)),
                music_suggestions=MusicSuggestionService(ItunesGateway(http_client)),
                music_service=music_service,
                playlist_service=PlaylistService(PgPlaylistRepository(pool), hub),
            )
            await report_service.resume()
            try:
                yield
            finally:
                report_service.close()
                music_service.close()
                await pool.close()

    app = FastAPI(
        title="Hunter · Last Days",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
    )
    register_middlewares(app, settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(google_auth.router)
    app.include_router(account.router)
    app.include_router(chat.router)
    app.include_router(dice.router)
    app.include_router(games.router)
    app.include_router(reports.router)
    app.include_router(game_folders.router)
    app.include_router(initiative.router)
    app.include_router(characters.router)
    app.include_router(sheet_items.router)
    app.include_router(resources.router)
    app.include_router(portraits.router)
    app.include_router(players.router)
    app.include_router(images.router)
    app.include_router(music.router)
    app.include_router(playlists.router)
    app.include_router(npcs.router)
    app.include_router(realtime.router)
    app.include_router(realtime_endpoint.router)
    return app
