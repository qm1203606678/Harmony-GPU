-- Export all hardware GPU counters as a lossless long table.
-- Includes all GPU counter groups (General/System/Vertex/Fragment/Primitive/Memory/Compute).
-- Does not include the separate GPU Memory / CPU Frequency tracks.
SELECT
    c.ts - b.start_ts AS relative_ns,
    g.id AS track_id,
    g.name AS counter_name,
    COALESCE(g.unit, '') AS unit,
    c.value AS value
FROM counter AS c
JOIN gpu_counter_track AS g ON g.id = c.track_id
CROSS JOIN trace_bounds AS b
ORDER BY c.ts, c.track_id, c.id;
