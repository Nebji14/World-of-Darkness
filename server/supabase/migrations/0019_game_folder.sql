-- 0019_game_folder.sql
-- Dossiers de l'historique : le MJ y range les parties terminées.
--
--   * une partie est dans un seul dossier, ou dans aucun ;
--   * supprimer un dossier laisse ses parties, sans dossier.
--
-- Sécurité : RLS activée sans aucune politique. Seul le serveur FastAPI lit et
-- écrit cette table.

create table public.game_folder (
    id         uuid primary key default gen_random_uuid(),
    name       text not null,
    created_at timestamptz not null default now(),

    constraint game_folder_name_length check (char_length(name) between 1 and 60)
);

comment on table public.game_folder is
    'Dossier de l''historique des parties, géré par le MJ.';

alter table public.game
    add column folder_id uuid references public.game_folder (id) on delete set null;

create index game_folder_id_idx on public.game (folder_id);

alter table public.game_folder enable row level security;

revoke all on table public.game_folder from anon, authenticated;
