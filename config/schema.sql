-- Run this in the Supabase SQL editor to set up the pipeline schema.

create table if not exists generation_log (
    id              bigint primary key generated always as identity,
    request_id      text not null,
    output_url      text,
    video_id        text not null,
    shot_index      integer not null,
    status          text not null,
    logged_at       timestamptz not null default now()
);

create index if not exists generation_log_video_id_idx on generation_log (video_id);

-- ─────────────────────────────────────────────────────────────────────────────

create table if not exists upload_log (
    id                  bigint primary key generated always as identity,
    video_id            text not null,
    platform            text not null,
    platform_video_id   text,
    title               text,
    upload_timestamp    timestamptz not null default now()
);

create index if not exists upload_log_video_id_idx on upload_log (video_id);

-- ─────────────────────────────────────────────────────────────────────────────

create table if not exists video_metrics (
    id                  bigint primary key generated always as identity,
    video_id            text not null,
    platform            text not null,
    views               integer default 0,
    ctr                 numeric(5,2),
    watch_time_pct      numeric(5,2),
    comments            integer default 0,
    shares              integer default 0,
    revenue             numeric(10,4) default 0,
    pulled_at           timestamptz not null default now()
);

create index if not exists video_metrics_video_id_idx on video_metrics (video_id);

-- ─────────────────────────────────────────────────────────────────────────────

create table if not exists weekly_summaries (
    id              bigint primary key generated always as identity,
    week_start      date not null unique,
    videos_posted   integer default 0,
    total_views     bigint default 0,
    top_video_id    text,
    revenue_est     numeric(10,4) default 0,
    recommendations text,
    created_at      timestamptz not null default now()
);
