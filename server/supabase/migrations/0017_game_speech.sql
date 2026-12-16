-- 0017_game_speech.sql
-- Paroles transcrites pendant une partie, et pause de l'enregistrement.
--
--   * seul le texte est gardé : aucun son n'est stocké ;
--   * un extrait envoyé deux fois (réponse perdue) n'est enregistré qu'une fois ;
--   * les paroles survivent à la suppression du compte, sans son nom.
--
-- Sécurité : RLS activée sans aucune politique. Seul le serveur FastAPI lit et
-- écrit cette table.

alter table public.game add column recording_paused_at timestamptz;

comment on column public.game.recording_paused_at is
    'Début de la pause de l''enregistrement ; NULL quand il tourne.';

create table public.game_speech (
    id         uuid primary key default gen_random_uuid(),
    game_id    uuid not null references public.game (id) on delete cascade,
    account_id uuid references public.account (id) on delete set null,
    clip_id    uuid not null,
    position   smallint not null,
    spoken_at  timestamptz not null,
    body       text not null,

    constraint game_speech_clip_key unique (clip_id, position),
    constraint game_speech_body_length check (char_length(body) between 1 and 2000)
);

comment on table public.game_speech is
    'Paroles transcrites pendant une partie, une ligne par phrase.';
comment on column public.game_speech.clip_id is
    'Extrait sonore d''origine, numéroté par le navigateur ; le son n''est pas gardé.';

create index game_speech_game_idx on public.game_speech (game_id, spoken_at);
create index game_speech_account_idx on public.game_speech (account_id);

alter table public.game_speech enable row level security;

revoke all on table public.game_speech from anon, authenticated;
