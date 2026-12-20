-- NovaPath Platform Schema for Supabase (PostgreSQL)
-- Run this in Supabase SQL Editor or via Supabase CLI / psql

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Captured user interactions & quality scores (Algorithms 1 & 2)
CREATE TABLE IF NOT EXISTS public.novapath_interactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    engine_id TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'build',
    sanitized_prompt TEXT NOT NULL,
    blueprint_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    quality_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    user_approved BOOLEAN NOT NULL DEFAULT FALSE,
    downloaded_artifact BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_novapath_interactions_engine
    ON public.novapath_interactions (engine_id, created_at DESC);

-- 2. Successful blueprints for Few-Shot retrieval (Algorithm 4)
CREATE TABLE IF NOT EXISTS public.novapath_blueprints (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    engine_id TEXT NOT NULL,
    prompt_summary TEXT NOT NULL,
    blueprint_json JSONB NOT NULL,
    quality_score DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_novapath_blueprints_engine
    ON public.novapath_blueprints (engine_id, quality_score DESC);

-- 3. LoRA / Model version registry & rollback history (Algorithm 3)
CREATE TABLE IF NOT EXISTS public.novapath_model_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    engine_id TEXT NOT NULL,
    version TEXT NOT NULL,
    adapter_path TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (engine_id, version)
);

-- 4. Platform telemetry & watchdog snapshots
CREATE TABLE IF NOT EXISTS public.novapath_telemetry_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_name TEXT NOT NULL DEFAULT 'NovaPath',
    engines_online INTEGER NOT NULL DEFAULT 0,
    net_monthly_margin_usd DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    watchdog_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Live preview sessions metadata (Algorithm 7)
CREATE TABLE IF NOT EXISTS public.novapath_preview_sessions (
    session_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    engine_id TEXT NOT NULL,
    tier TEXT NOT NULL,
    current_stage TEXT NOT NULL DEFAULT 'queued',
    watermarked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);

-- Enable Row Level Security (RLS) on all tables
ALTER TABLE public.novapath_interactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.novapath_blueprints ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.novapath_model_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.novapath_telemetry_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.novapath_preview_sessions ENABLE ROW LEVEL SECURITY;

-- Service-role full access policies (backend API uses SUPABASE_SERVICE_ROLE_KEY)
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'novapath_interactions',
        'novapath_blueprints',
        'novapath_model_versions',
        'novapath_telemetry_snapshots',
        'novapath_preview_sessions'
    ]
    LOOP
        EXECUTE format(
            'DROP POLICY IF EXISTS "service_role_all_%s" ON public.%I;',
            tbl, tbl
        );
        EXECUTE format(
            'CREATE POLICY "service_role_all_%s" ON public.%I FOR ALL TO service_role USING (true) WITH CHECK (true);',
            tbl, tbl
        );
    END LOOP;
END $$;
