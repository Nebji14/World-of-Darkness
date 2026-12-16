-- 0016_games.sql
-- Parties de la campagne, et présence des joueurs pendant chacune.
--
--   * une partie est en cours tant que `ended_at` est NULL ; une seule à la fois ;
--   * une ligne de présence par passage : un joueur parti puis revenu en a deux ;
--   * la présence survit à la suppression du compte, sans son nom.
--
-- Sécurité : RLS activée sans aucune politique. Seul le serveur FastAPI lit et
-- écrit ces tables.

create table public.game (
    id         uuid primary key default gen_random_uuid(),
    started_at timestamptz not null,
    ended_at   timestamptz,

    constraint game_period check (ended_at >= started_at)
);

comment on table public.game is
    'Partie de la campagne, délimitée par le MJ ; en cours tant que ended_at est NULL.';

create unique index game_single_running_key on public.game ((true)) where ended_at is null;

create table public.game_attendance (
    id         uuid primary key default gen_random_uuid(),
    game_id    uuid not null references public.game (id) on delete cascade,
    account_id uuid references public.account (id) on delete set null,
    arrived_at timestamptz not null,
    left_at    timestamptz,

    constraint game_attendance_period check (left_at >= arrived_at)
);

comment on table public.game_attendance is
    'Passages des joueurs pendant une partie ; left_at est NULL tant que le joueur est là.';
comment on column public.game_attendance.account_id is
    'Joueur présent ; NULL si son compte a été supprimé définitivement.';

create index game_attendance_game_idx on public.game_attendance (game_id, account_id, arrived_at);
create index game_attendance_account_idx on public.game_attendance (account_id);

-- Un joueur n'a qu'un passage ouvert à la fois.
create unique index game_attendance_open_key
    on public.game_attendance (game_id, account_id) where left_at is null;

alter table public.game enable row level security;
alter table public.game_attendance enable row level security;

revoke all on table public.game, public.game_attendance from anon, authenticated;
