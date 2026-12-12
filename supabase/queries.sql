-- Fieldnote validation queries (Milestone 7.2).
-- Run in the Supabase SQL Editor after the app has saved at least one trip.
-- auth.uid() works in the SQL Editor only when you use "Run as authenticated user",
-- so these copies also accept a pasted user id.

-- 1. Trips for the signed-in user, newest first.
select
  id,
  title,
  destination,
  start_date,
  end_date,
  travelers,
  travel_style,
  vibe,
  status,
  budget,
  estimated_cost,
  currency,
  generation_source,
  updated_at
from public.trips
where owner_id = auth.uid()
order by updated_at desc;

-- 2. One itinerary with its days and activities.
-- Replace the uuid before running.
select
  t.title,
  t.destination,
  t.estimated_cost as trip_cost,
  d.day_number,
  d.day_date,
  d.title as day_title,
  d.estimated_cost as day_cost,
  a.sort_order,
  a.start_time,
  a.end_time,
  a.time_block,
  a.category,
  a.title as activity,
  a.location,
  a.estimated_cost as activity_cost
from public.trips t
join public.itinerary_days d on d.trip_id = t.id
join public.activities a on a.day_id = d.id
where t.id = '00000000-0000-0000-0000-000000000000'
order by d.day_number, a.sort_order;

-- 3. Day totals must match the sum of their activities.
select
  d.trip_id,
  d.day_number,
  d.estimated_cost as stored_total,
  coalesce(sum(a.estimated_cost), 0) as activity_sum
from public.itinerary_days d
left join public.activities a on a.day_id = d.id
group by d.id, d.trip_id, d.day_number, d.estimated_cost
having abs(d.estimated_cost - coalesce(sum(a.estimated_cost), 0)) > 0.05
order by d.trip_id, d.day_number;

-- 4. Trip totals must match the sum of their days.
select
  t.id,
  t.title,
  t.estimated_cost as stored_total,
  coalesce(sum(d.estimated_cost), 0) as day_sum
from public.trips t
left join public.itinerary_days d on d.trip_id = t.id
group by t.id, t.title, t.estimated_cost
having abs(t.estimated_cost - coalesce(sum(d.estimated_cost), 0)) > 0.05;

-- 5. Trips that run over the saved budget.
select id, title, destination, budget, estimated_cost, currency
from public.trips
where budget > 0
  and estimated_cost > budget
order by (estimated_cost - budget) desc;

-- 6. Shared planning: invites and members for a trip.
select 'invite' as kind, i.email as who, i.role, i.created_at
from public.trip_invites i
where i.trip_id = '00000000-0000-0000-0000-000000000000'
union all
select 'member', p.email, m.role, m.created_at
from public.trip_members m
join public.profiles p on p.id = m.user_id
where m.trip_id = '00000000-0000-0000-0000-000000000000'
order by created_at;

-- 7. Recent destination recommendations cached for this user.
select created_at, query, results
from public.recommendations
where user_id = auth.uid()
order by created_at desc
limit 10;

-- 8. Edit an activity title (example). Replace both uuids.
-- update public.activities
-- set title = 'Sunset walk along the water', notes = 'Moved later so dinner is after dark'
-- where id = '00000000-0000-0000-0000-000000000000'
--   and trip_id = '00000000-0000-0000-0000-000000000000';

-- 9. Archive a trip instead of deleting it.
-- update public.trips
-- set status = 'archived'
-- where id = '00000000-0000-0000-0000-000000000000'
--   and owner_id = auth.uid();

-- 10. Cost mix for a trip, useful when checking vibe and budget.
select
  a.category,
  count(*) as stops,
  sum(a.estimated_cost) as cost
from public.activities a
where a.trip_id = '00000000-0000-0000-0000-000000000000'
group by a.category
order by cost desc;
