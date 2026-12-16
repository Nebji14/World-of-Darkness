-- 0018_game_report.sql
-- Résumé de chaque partie, rédigé à partir des paroles puis corrigé par le MJ.
--
--   * une partie a au plus un résumé ; il disparaît avec elle ;
--   * `transcript` garde le document Markdown remis à l'IA ;
--   * `revision` empêche d'écraser une correction faite depuis une autre fenêtre.
--
-- Sécurité : RLS activée sans aucune politique. Seul le serveur FastAPI lit et
-- écrit cette table.

create table public.game_report (
    game_id    uuid primary key references public.game (id) on delete cascade,
    status     text not null default 'writing',
    failure    text,
    transcript text not null default '',
    title      text not null default '',
    body       text not null default '',
    revision   integer not null default 0,
    updated_at timestamptz not null default now(),

    constraint game_report_status check (status in ('writing', 'ready', 'empty', 'failed')),
    constraint game_report_failure check ((status = 'failed') = (failure is not null)),
    constraint game_report_title_length check (char_length(title) <= 120),
    constraint game_report_body_length check (char_length(body) <= 40000)
);

comment on table public.game_report is
    'Résumé d''une partie terminée, visible du MJ seul.';
comment on column public.game_report.status is
    'writing : rédaction en cours ; ready : à lire ; empty : aucune parole ; failed : à relancer.';

alter table public.game_report enable row level security;

revoke all on table public.game_report from anon, authenticated;
