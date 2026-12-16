-- 0015_chat_private_reads.sql
-- Lecture des échanges privés : le voyant d'un message reçu hors connexion
-- reste allumé jusqu'à ce que son destinataire ouvre l'échange.
--
--   * une ligne par lecteur et par interlocuteur ;
--   * `last_position` est le rang du dernier message lu de cet échange.
--
-- Sécurité : RLS activée sans aucune politique. Seul le serveur FastAPI lit et
-- écrit cette table.

create table public.chat_private_read (
    account_id    uuid not null references public.account (id) on delete cascade,
    peer_id       uuid not null references public.account (id) on delete cascade,
    last_position bigint not null,

    constraint chat_private_read_pkey primary key (account_id, peer_id),
    constraint chat_private_read_other_peer check (account_id <> peer_id)
);

comment on table public.chat_private_read is
    'Dernier message lu par un participant dans chacun de ses échanges privés.';

create index chat_private_read_peer_idx on public.chat_private_read (peer_id);

-- Les messages antérieurs sont tenus pour lus : aucun voyant à la mise en place.
insert into public.chat_private_read (account_id, peer_id, last_position)
select recipient_id, author_id, max(position)
from public.chat_message
where channel = 'private' and author_id is not null and author_id <> recipient_id
group by recipient_id, author_id;

alter table public.chat_private_read enable row level security;

revoke all on table public.chat_private_read from anon, authenticated;
