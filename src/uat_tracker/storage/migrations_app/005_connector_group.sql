-- Database Connector group chosen for an application on this PC (Round 23, 11-Dec-2026).
-- app_key = collapse(application) (connector_handoff.lookup_key); profile_name / group_name are stored
-- exactly as read from Connector's script_groups.json (not trimmed). The Connector exe path chosen with
-- Browse... lives in the existing settings table (key 'connector.path'). 001-004 are left as they were.

CREATE TABLE IF NOT EXISTS connector_group (
    app_key      TEXT PRIMARY KEY,
    profile_name TEXT NOT NULL,
    group_name   TEXT NOT NULL
);
