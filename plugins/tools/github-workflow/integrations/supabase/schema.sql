-- Breder queue schema, deployment draft. Dedicated trusted project only.
-- Install once through Supabase migration tooling after project confirmation.
begin;
create schema breder_queue;
revoke all on schema breder_queue from public, anon, authenticated, service_role;

create table breder_queue.repositories (
  repo_key text primary key check (repo_key = lower(repo_key) and repo_key ~ '^[a-z0-9.-]+/[a-z0-9_.-]+/[a-z0-9_.-]+$'),
  created_at timestamptz not null default now()
);
create table breder_queue.agents (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(name) between 1 and 120),
  created_at timestamptz not null default now()
);
create table breder_queue.queue_items (
  id bigint generated always as identity primary key,
  repo_key text not null references breder_queue.repositories,
  flow text not null check (flow in ('issue-to-pr','pr-review','pr-review-fix')),
  kind text generated always as (case when flow='issue-to-pr' then 'issue' else 'pr' end) stored,
  number bigint not null check (number>0),
  state text not null check (state in ('pending','in_progress','waiting','blocked','processed','ineligible')),
  rank integer[] not null check (cardinality(rank) between 1 and 5 and array_position(rank,null) is null),
  context_key text not null check (length(context_key) between 1 and 256),
  observed_key text not null check (length(observed_key) between 1 and 256),
  observed_at timestamptz not null,
  eligible boolean not null,
  revision bigint not null default 1,
  reason text not null,
  return_condition text,
  result jsonb not null default '{}'::jsonb check (jsonb_typeof(result)='object'),
  claim_token uuid,
  agent_id uuid references breder_queue.agents,
  updated_at timestamptz not null default now(),
  unique(repo_key,flow,number),
  check ((state='in_progress' and claim_token is not null and agent_id is not null)
      or (state<>'in_progress' and claim_token is null and agent_id is null))
);
-- A PR cannot be reviewed and fixed at the same time by cooperating agents.
create unique index queue_one_active_per_item on breder_queue.queue_items(repo_key,kind,number) where state='in_progress';
create index queue_pending_order on breder_queue.queue_items(repo_key,flow,rank,number) where state='pending';
create table breder_queue.reservations (
  item_id bigint not null references breder_queue.queue_items,
  token uuid not null,
  agent_id uuid not null references breder_queue.agents,
  claimed_at timestamptz not null default now(),
  released_at timestamptz,
  primary key(item_id,token)
);
create unique index reservation_one_active on breder_queue.reservations(item_id) where released_at is null;
create table breder_queue.queue_events (
  id bigint generated always as identity primary key,
  item_id bigint not null references breder_queue.queue_items,
  revision bigint not null,
  action text not null,
  state text not null,
  context_key text not null,
  agent_id uuid references breder_queue.agents,
  reason text not null,
  detail jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique(item_id,revision)
);
create table breder_queue.review_history (
  repo_key text not null references breder_queue.repositories,
  pr_number bigint not null check(pr_number>0),
  review_id text not null,
  head_sha text not null check(head_sha ~ '^[0-9a-f]{40,64}$'),
  decision text not null check(decision in ('APPROVE','REQUEST_CHANGES','COMMENT')),
  context_key text not null,
  created_at timestamptz not null default now(),
  primary key(repo_key,pr_number,review_id)
);
create table breder_queue.worktrees (
  id uuid primary key default gen_random_uuid(),
  item_id bigint not null,
  token uuid not null,
  alias text not null,
  status text not null check(status in ('created','preserved','removed','failed')),
  head_sha text,
  updated_at timestamptz not null default now(),
  foreign key(item_id,token) references breder_queue.reservations(item_id,token),
  unique(item_id,token,alias)
);
create table breder_queue.queue_syncs (
  id bigint generated always as identity primary key,
  repo_key text not null references breder_queue.repositories,
  flow text not null check(flow in ('issue-to-pr','pr-review','pr-review-fix')),
  agent_id uuid not null references breder_queue.agents,
  status text not null check(status in ('complete','partial','unavailable')),
  observed_at timestamptz not null,
  detail jsonb not null default '{}'::jsonb
);

-- All mutating queue RPCs serialize per repository on its row.
-- No implicit retry/expiry of claims. GitHub evidence is checked by caller.
create function breder_queue.observe(
  p_repo text,p_flow text,p_number bigint,p_rank integer[],p_key text,
  p_observed_at timestamptz,p_eligible boolean,p_expected bigint,
  p_reactivate boolean,p_reason text
) returns breder_queue.queue_items
language plpgsql security invoker set search_path=pg_catalog,breder_queue as $$
declare q breder_queue.queue_items;
begin
  if p_eligible is null or p_reactivate is null or p_reason is null or btrim(p_reason)='' then
    raise exception 'invalid observation';
  end if;
  insert into breder_queue.repositories(repo_key) values(p_repo) on conflict do nothing;
  perform 1 from breder_queue.repositories where repo_key=p_repo for update;
  select * into q from breder_queue.queue_items where repo_key=p_repo and flow=p_flow and number=p_number;
  if not found then
    if p_expected is not null then raise exception 'stale revision'; end if;
    insert into breder_queue.queue_items(repo_key,flow,number,state,rank,context_key,observed_key,observed_at,eligible,reason)
    values(p_repo,p_flow,p_number,case when p_eligible then 'pending' else 'ineligible' end,p_rank,p_key,p_key,p_observed_at,p_eligible,p_reason)
    returning * into q;
  else
    if p_expected is distinct from q.revision or p_observed_at<q.observed_at then raise exception 'stale observation'; end if;
    if q.state='in_progress' then return q; end if;
    -- A routine observation never clears a waiting/blocked/processed state.
    update breder_queue.queue_items set
      state=case when not p_eligible then 'ineligible'
                 when state='pending' or p_reactivate then 'pending' else state end,
      context_key=case when p_eligible and (state='pending' or p_reactivate) then p_key else context_key end,
      observed_key=p_key,observed_at=p_observed_at,eligible=p_eligible,rank=p_rank,
      reason=case when not p_eligible or state='pending' or p_reactivate then p_reason else reason end,
      return_condition=case when p_eligible and p_reactivate then null else return_condition end,
      revision=revision+1,updated_at=now()
    where id=q.id returning * into q;
  end if;
  insert into breder_queue.queue_events(item_id,revision,action,state,context_key,reason)
  values(q.id,q.revision,'observe',q.state,q.context_key,p_reason);
  return q;
end $$;

create function breder_queue.claim(
  p_repo text,p_flow text,p_agent uuid,p_number bigint default null
) returns setof breder_queue.queue_items
language plpgsql security invoker set search_path=pg_catalog,breder_queue as $$
declare q breder_queue.queue_items; t uuid:=gen_random_uuid();
begin
  perform 1 from breder_queue.repositories where repo_key=p_repo for update;
  if not found then return; end if;
  select i.* into q from breder_queue.queue_items i
  where i.repo_key=p_repo and i.flow=p_flow and i.state='pending' and i.eligible
    and (p_number is null or i.number=p_number)
    and not exists(select 1 from breder_queue.queue_items a where a.repo_key=i.repo_key and a.kind=i.kind and a.number=i.number and a.state='in_progress')
  order by i.rank,i.number limit 1 for update;
  if not found then return; end if;
  update breder_queue.queue_items set state='in_progress',claim_token=t,agent_id=p_agent,
    revision=revision+1,reason='reserved',updated_at=now() where id=q.id returning * into q;
  insert into breder_queue.reservations(item_id,token,agent_id) values(q.id,t,p_agent);
  insert into breder_queue.queue_events(item_id,revision,action,state,context_key,agent_id,reason)
  values(q.id,q.revision,'claim',q.state,q.context_key,p_agent,q.reason);
  return next q;
end $$;

create function breder_queue.claim_related(
  p_repo text,p_primary bigint,p_token uuid,p_numbers bigint[]
) returns setof breder_queue.queue_items
language plpgsql security invoker set search_path=pg_catalog,breder_queue as $$
declare primary_item breder_queue.queue_items; q breder_queue.queue_items; n bigint;
begin
  perform 1 from breder_queue.repositories where repo_key=p_repo for update;
  select * into primary_item from breder_queue.queue_items where id=p_primary and repo_key=p_repo and flow='issue-to-pr' and state='in_progress' and claim_token=p_token;
  if not found then raise exception 'invalid primary claim'; end if;
  if p_numbers is null or cardinality(p_numbers)=0 or array_position(p_numbers,null) is not null then raise exception 'invalid related group'; end if;
  for n in select distinct x from unnest(p_numbers) x order by x loop
    if n=primary_item.number then continue; end if;
    select * into q from breder_queue.queue_items where repo_key=p_repo and flow='issue-to-pr' and number=n and state='pending' and eligible for update;
    if not found then raise exception 'related issue % unavailable',n; end if;
    update breder_queue.queue_items set state='in_progress',claim_token=p_token,agent_id=primary_item.agent_id,revision=revision+1,reason='reserved with primary',updated_at=now() where id=q.id returning * into q;
    insert into breder_queue.reservations(item_id,token,agent_id) values(q.id,p_token,primary_item.agent_id);
    insert into breder_queue.queue_events(item_id,revision,action,state,context_key,agent_id,reason,detail)
    values(q.id,q.revision,'claim_related',q.state,q.context_key,primary_item.agent_id,q.reason,jsonb_build_object('primary_id',p_primary));
    return next q;
  end loop;
end $$;

create function breder_queue.finish(
  p_repo text,p_item bigint,p_token uuid,p_expected bigint,p_state text,
  p_reason text,p_return_condition text,p_result jsonb
) returns breder_queue.queue_items
language plpgsql security invoker set search_path=pg_catalog,breder_queue as $$
declare q breder_queue.queue_items; a uuid;
begin
  if p_state is null or p_state not in ('pending','waiting','blocked','processed','ineligible') or p_reason is null or btrim(p_reason)='' then raise exception 'invalid transition'; end if;
  if p_state in ('waiting','blocked') and coalesce(btrim(p_return_condition),'')='' then raise exception 'return condition required'; end if;
  perform 1 from breder_queue.repositories where repo_key=p_repo for update;
  select * into q from breder_queue.queue_items where repo_key=p_repo and id=p_item and state='in_progress' and claim_token=p_token and revision=p_expected for update;
  if not found then raise exception 'stale or foreign claim'; end if;
  a:=q.agent_id;
  update breder_queue.reservations set released_at=now() where item_id=q.id and token=p_token and released_at is null;
  if not found then raise exception 'active reservation missing'; end if;
  update breder_queue.queue_items set state=p_state,reason=p_reason,return_condition=p_return_condition,
    result=p_result,claim_token=null,agent_id=null,revision=revision+1,updated_at=now()
    where id=q.id returning * into q;
  insert into breder_queue.queue_events(item_id,revision,action,state,context_key,agent_id,reason,detail)
  values(q.id,q.revision,'finish',q.state,q.context_key,a,q.reason,p_result);
  return q;
end $$;

-- Trusted administrative SQL/MCP access only. Not a public Data API.
-- Do not expose the schema or add permissive RLS policies.
do $$ declare t text; begin
  foreach t in array array['repositories','agents','queue_items','reservations','queue_events','review_history','worktrees','queue_syncs'] loop
    execute format('alter table breder_queue.%I enable row level security',t);
  end loop;
end $$;
revoke all on all tables in schema breder_queue from public, anon, authenticated, service_role;
revoke all on all sequences in schema breder_queue from public, anon, authenticated, service_role;
revoke execute on all functions in schema breder_queue from public, anon, authenticated, service_role;
alter default privileges in schema breder_queue revoke execute on functions from public;
commit;
