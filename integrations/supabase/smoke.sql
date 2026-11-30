-- Run only after installing the schema in a disposable or dedicated test database.
-- No persistent fixtures: entire test is rolled back.
begin;
do $$
declare a uuid; b uuid; q breder_queue.queue_items; r breder_queue.queue_items; other breder_queue.queue_items; t timestamptz:=clock_timestamp(); failed boolean;
begin
 insert into breder_queue.agents(name) values('test-a') returning id into a;
 insert into breder_queue.agents(name) values('test-b') returning id into b;
 q:=breder_queue.observe('github.com/queue-test/fixture','pr-review-fix',10,array[0],'head-a',t,true,null,false,'fixture');
 other:=breder_queue.observe('github.com/queue-test/fixture','pr-review-fix',20,array[0],'head-b',t,true,null,false,'fixture');
 r:=breder_queue.observe('github.com/queue-test/fixture','pr-review',10,array[0],'head-a',t,true,null,false,'fixture');
 select * into q from breder_queue.claim('github.com/queue-test/fixture','pr-review-fix',a);
 if q.number is distinct from 10 then raise exception 'wrong ordering'; end if;
 if exists(select 1 from breder_queue.claim('github.com/queue-test/fixture','pr-review',b)) then raise exception 'cross-flow duplicate'; end if;
 select * into other from breder_queue.claim('github.com/queue-test/fixture','pr-review-fix',b);
 if other.number is distinct from 20 then raise exception 'second claim did not advance'; end if;
 failed:=false;
 begin perform breder_queue.finish(q.repo_key,q.id,gen_random_uuid(),q.revision,'processed','invalid',null,'{}'); exception when raise_exception then failed:=true; end;
 if not failed then raise exception 'foreign token accepted'; end if;
 q:=breder_queue.finish(q.repo_key,q.id,q.claim_token,q.revision,'waiting','push verified','new review','{"head":"head-new"}');
 q:=breder_queue.observe(q.repo_key,q.flow,q.number,array[0],'head-new',t+interval '1 second',true,q.revision,false,'label still present');
 if q.state<>'waiting' then raise exception 'repeated fix'; end if;
 q:=breder_queue.observe(q.repo_key,q.flow,q.number,array[0],'new-feedback',t+interval '2 seconds',true,q.revision,true,'new actionable feedback');
 if q.state<>'pending' then raise exception 'new feedback not reactivated'; end if;
 failed:=false;
 begin perform breder_queue.observe(q.repo_key,q.flow,q.number,array[0],'stale',t,true,q.revision,false,'stale observation'); exception when raise_exception then failed:=true; end;
 if not failed then raise exception 'stale observation accepted'; end if;
 if has_schema_privilege('anon','breder_queue','USAGE') or has_schema_privilege('authenticated','breder_queue','USAGE') then raise exception 'schema exposed'; end if;
end $$;
rollback;
