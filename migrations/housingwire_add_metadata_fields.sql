-- Migration: Add enhanced metadata fields to housingwire_articles table
-- Date: 2025-11-27
-- Description: Adds fields for author_link, author_bio, primary_category, secondary_categories, and metadata JSON

-- Add new columns
ALTER TABLE housingwire_articles 
ADD COLUMN IF NOT EXISTS author_link VARCHAR(500),
ADD COLUMN IF NOT EXISTS author_bio TEXT,
ADD COLUMN IF NOT EXISTS primary_category VARCHAR(100),
ADD COLUMN IF NOT EXISTS secondary_categories JSONB,
ADD COLUMN IF NOT EXISTS article_metadata JSONB;

-- Create index on primary_category for better query performance
CREATE INDEX IF NOT EXISTS idx_housingwire_articles_primary_category 
ON housingwire_articles(primary_category);

-- Optional: Migrate existing category data to primary_category
-- UPDATE housingwire_articles 
-- SET primary_category = category 
-- WHERE primary_category IS NULL AND category IS NOT NULL;

-- Rollback script (if needed):
-- DROP INDEX IF EXISTS idx_housingwire_articles_primary_category;
-- ALTER TABLE housingwire_articles 
-- DROP COLUMN IF EXISTS article_metadata,
-- DROP COLUMN IF EXISTS secondary_categories,
-- DROP COLUMN IF EXISTS primary_category,
-- DROP COLUMN IF EXISTS author_bio,
-- DROP COLUMN IF EXISTS author_link;

