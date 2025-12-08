"""create_scraper_specific_tables

Revision ID: 3d81df21d9f9
Revises: 1d707375b025
Create Date: 2025-12-02 16:33:28.114921

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "3d81df21d9f9"
down_revision = "1d707375b025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ============================================================================
    # REGGORA SCRAPER TABLES
    # ============================================================================

    # Create reggora_resources table
    op.create_table(
        "reggora_resources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.Column("author", sa.String(length=200), nullable=True),
        sa.Column("publication_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_modified", sa.DateTime(timezone=True), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("tags", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("meta_description", sa.Text(), nullable=True),
        sa.Column("meta_keywords", sa.Text(), nullable=True),
        sa.Column("word_count", sa.Integer(), nullable=True),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=True, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reggora_resources_id", "reggora_resources", ["id"], unique=False)
    op.create_index("ix_reggora_resources_url", "reggora_resources", ["url"], unique=True)
    op.create_index(
        "idx_reggora_resources_category",
        "reggora_resources",
        ["category"],
        unique=False,
    )
    op.create_index(
        "idx_reggora_resources_scraped_at",
        "reggora_resources",
        ["scraped_at"],
        unique=False,
    )

    # Create reggora_images table
    op.create_table(
        "reggora_images",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("alt_text", sa.String(length=500), nullable=True),
        sa.Column("caption", sa.Text(), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["resource_id"], ["reggora_resources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reggora_images_id", "reggora_images", ["id"], unique=False)
    op.create_index("ix_reggora_images_resource_id", "reggora_images", ["resource_id"], unique=False)

    # Create reggora_links table
    op.create_table(
        "reggora_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("text", sa.String(length=500), nullable=True),
        sa.Column("is_internal", sa.Boolean(), nullable=True, server_default="false"),
        sa.Column("is_external", sa.Boolean(), nullable=True, server_default="false"),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["resource_id"], ["reggora_resources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reggora_links_id", "reggora_links", ["id"], unique=False)
    op.create_index("ix_reggora_links_resource_id", "reggora_links", ["resource_id"], unique=False)

    # Create reggora_scraping_logs table
    op.create_table(
        "reggora_scraping_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("response_time", sa.Integer(), nullable=True),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reggora_scraping_logs_id", "reggora_scraping_logs", ["id"], unique=False)
    op.create_index("ix_reggora_scraping_logs_url", "reggora_scraping_logs", ["url"], unique=False)
    op.create_index(
        "ix_reggora_scraping_logs_scraped_at",
        "reggora_scraping_logs",
        ["scraped_at"],
        unique=False,
    )

    # Create reggora_scraping_sessions table
    op.create_table(
        "reggora_scraping_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_name", sa.String(length=200), nullable=False),
        sa.Column("total_urls", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("completed_urls", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("failed_urls", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("skipped_urls", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("status", sa.String(length=50), nullable=True, server_default="running"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "last_activity",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("config", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_reggora_scraping_sessions_id",
        "reggora_scraping_sessions",
        ["id"],
        unique=False,
    )

    # Create reggora_scraping_progress table
    op.create_table(
        "reggora_scraping_progress",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("last_attempt", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("response_time", sa.Integer(), nullable=True),
        sa.Column("resource_id", sa.Integer(), nullable=True),
        sa.Column("session_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["resource_id"], ["reggora_resources.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["session_id"], ["reggora_scraping_sessions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_reggora_scraping_progress_id",
        "reggora_scraping_progress",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_reggora_scraping_progress_url",
        "reggora_scraping_progress",
        ["url"],
        unique=True,
    )

    # ============================================================================
    # HOUSINGWIRE SCRAPER TABLES
    # ============================================================================

    # Create housingwire_tags table (must be created before housingwire_articles due to foreign key)
    op.create_table(
        "housingwire_tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_housingwire_tags_id", "housingwire_tags", ["id"], unique=False)
    op.create_index("ix_housingwire_tags_name", "housingwire_tags", ["name"], unique=True)

    # Create housingwire_categories table
    op.create_table(
        "housingwire_categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_housingwire_categories_id", "housingwire_categories", ["id"], unique=False)
    op.create_index(
        "ix_housingwire_categories_name",
        "housingwire_categories",
        ["name"],
        unique=True,
    )
    op.create_index(
        "ix_housingwire_categories_slug",
        "housingwire_categories",
        ["slug"],
        unique=True,
    )

    # Create housingwire_articles table (without metadata fields - those will be added in next migration)
    op.create_table(
        "housingwire_articles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("author", sa.String(length=200), nullable=True),
        sa.Column("published_date", sa.Date(), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=True, server_default="true"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_housingwire_articles_id", "housingwire_articles", ["id"], unique=False)
    op.create_index("ix_housingwire_articles_url", "housingwire_articles", ["url"], unique=True)
    op.create_index(
        "idx_housingwire_articles_category",
        "housingwire_articles",
        ["category"],
        unique=False,
    )
    op.create_index(
        "idx_housingwire_articles_published_date",
        "housingwire_articles",
        ["published_date"],
        unique=False,
    )

    # Create housingwire_article_tags association table
    op.create_table(
        "housingwire_article_tags",
        sa.Column("article_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["article_id"], ["housingwire_articles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tag_id"], ["housingwire_tags.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("article_id", "tag_id"),
    )

    # ============================================================================
    # FANNIE MAE SCRAPER TABLES
    # ============================================================================

    # Create fannie_mae_pages table
    op.create_table(
        "fannie_mae_pages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("useful_content", sa.Text(), nullable=True),
        sa.Column("page_type", sa.String(length=50), nullable=True),
        sa.Column("section", sa.String(length=100), nullable=True),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("last_modified", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("content_length", sa.Integer(), nullable=True),
        sa.Column("meta_description", sa.Text(), nullable=True),
        sa.Column("meta_keywords", sa.Text(), nullable=True),
        sa.Column("canonical_url", sa.String(length=1000), nullable=True),
        sa.Column("robots_meta", sa.Text(), nullable=True),
        sa.Column("local_file_path", sa.Text(), nullable=True),
        sa.Column("file_type", sa.String(length=20), nullable=True),
        sa.Column("author", sa.Text(), nullable=True),
        sa.Column("publish_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("modified_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("category", sa.Text(), nullable=True),
        sa.Column("tags", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("language", sa.String(length=10), nullable=True, server_default="en"),
        sa.Column("word_count", sa.Integer(), nullable=True),
        sa.Column("reading_time", sa.Integer(), nullable=True),
        sa.Column("social_media_links", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("related_articles", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("content_rating", sa.String(length=20), nullable=True),
        sa.Column("content_source", sa.String(length=100), nullable=True),
        sa.Column("content_license", sa.String(length=100), nullable=True),
        sa.Column("geographic_scope", sa.String(length=100), nullable=True),
        sa.Column("target_audience", sa.String(length=100), nullable=True),
        sa.Column("content_format", sa.String(length=50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fannie_mae_pages_id", "fannie_mae_pages", ["id"], unique=False)
    op.create_index("ix_fannie_mae_pages_url", "fannie_mae_pages", ["url"], unique=True)
    op.create_index("idx_fannie_mae_pages_type", "fannie_mae_pages", ["page_type"], unique=False)
    op.create_index("idx_fannie_mae_pages_section", "fannie_mae_pages", ["section"], unique=False)
    op.create_index(
        "idx_fannie_mae_pages_scraped_at",
        "fannie_mae_pages",
        ["scraped_at"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_pages_created_at",
        "fannie_mae_pages",
        ["created_at"],
        unique=False,
    )

    # Create fannie_mae_page_links table
    op.create_table(
        "fannie_mae_page_links",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_page_id", sa.String(length=36), nullable=False),
        sa.Column("target_url", sa.Text(), nullable=False),
        sa.Column("link_text", sa.Text(), nullable=True),
        sa.Column("link_type", sa.String(length=50), nullable=True),
        sa.Column("anchor_text", sa.Text(), nullable=True),
        sa.Column("rel_attributes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["source_page_id"], ["fannie_mae_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fannie_mae_page_links_id", "fannie_mae_page_links", ["id"], unique=False)
    op.create_index(
        "ix_fannie_mae_page_links_source_page_id",
        "fannie_mae_page_links",
        ["source_page_id"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_page_links_target",
        "fannie_mae_page_links",
        ["target_url"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_page_links_type",
        "fannie_mae_page_links",
        ["link_type"],
        unique=False,
    )

    # Create fannie_mae_page_images table
    op.create_table(
        "fannie_mae_page_images",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=False),
        sa.Column("alt_text", sa.Text(), nullable=True),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("file_type", sa.String(length=20), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["page_id"], ["fannie_mae_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fannie_mae_page_images_id", "fannie_mae_page_images", ["id"], unique=False)
    op.create_index(
        "ix_fannie_mae_page_images_page_id",
        "fannie_mae_page_images",
        ["page_id"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_page_images_type",
        "fannie_mae_page_images",
        ["file_type"],
        unique=False,
    )

    # Create fannie_mae_page_documents table
    op.create_table(
        "fannie_mae_page_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("document_url", sa.Text(), nullable=False),
        sa.Column("document_name", sa.Text(), nullable=True),
        sa.Column("file_type", sa.String(length=20), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("download_path", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["page_id"], ["fannie_mae_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_fannie_mae_page_documents_id",
        "fannie_mae_page_documents",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_page_documents_page_id",
        "fannie_mae_page_documents",
        ["page_id"],
        unique=False,
    )

    # Create fannie_mae_news_articles table
    op.create_table(
        "fannie_mae_news_articles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("headline", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("author", sa.Text(), nullable=True),
        sa.Column("publish_date", sa.Date(), nullable=True),
        sa.Column("article_type", sa.String(length=50), nullable=True),
        sa.Column("tags", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("featured_image_url", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["page_id"], ["fannie_mae_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_fannie_mae_news_articles_id",
        "fannie_mae_news_articles",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_news_articles_page_id",
        "fannie_mae_news_articles",
        ["page_id"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_news_articles_date",
        "fannie_mae_news_articles",
        ["publish_date"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_news_articles_type",
        "fannie_mae_news_articles",
        ["article_type"],
        unique=False,
    )

    # Create fannie_mae_financial_data table
    op.create_table(
        "fannie_mae_financial_data",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("data_type", sa.String(length=100), nullable=True),
        sa.Column("report_period", sa.String(length=50), nullable=True),
        sa.Column("data_category", sa.String(length=100), nullable=True),
        sa.Column("file_url", sa.Text(), nullable=True),
        sa.Column("file_type", sa.String(length=20), nullable=True),
        sa.Column("data_points", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["page_id"], ["fannie_mae_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_fannie_mae_financial_data_id",
        "fannie_mae_financial_data",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_financial_data_page_id",
        "fannie_mae_financial_data",
        ["page_id"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_financial_data_type",
        "fannie_mae_financial_data",
        ["data_type"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_financial_data_category",
        "fannie_mae_financial_data",
        ["data_category"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_financial_data_period",
        "fannie_mae_financial_data",
        ["report_period"],
        unique=False,
    )

    # Create fannie_mae_products_services table
    op.create_table(
        "fannie_mae_products_services",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("target_audience", sa.String(length=100), nullable=True),
        sa.Column("features", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("pricing_info", sa.Text(), nullable=True),
        sa.Column("availability_status", sa.String(length=50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["page_id"], ["fannie_mae_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_fannie_mae_products_services_id",
        "fannie_mae_products_services",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_products_services_page_id",
        "fannie_mae_products_services",
        ["page_id"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_products_category",
        "fannie_mae_products_services",
        ["category"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_products_audience",
        "fannie_mae_products_services",
        ["target_audience"],
        unique=False,
    )

    # Create fannie_mae_contact_info table
    op.create_table(
        "fannie_mae_contact_info",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("contact_type", sa.String(length=50), nullable=True),
        sa.Column("contact_value", sa.Text(), nullable=False),
        sa.Column("department", sa.String(length=100), nullable=True),
        sa.Column("purpose", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["page_id"], ["fannie_mae_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fannie_mae_contact_info_id", "fannie_mae_contact_info", ["id"], unique=False)
    op.create_index(
        "ix_fannie_mae_contact_info_page_id",
        "fannie_mae_contact_info",
        ["page_id"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_contact_type",
        "fannie_mae_contact_info",
        ["contact_type"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_contact_department",
        "fannie_mae_contact_info",
        ["department"],
        unique=False,
    )

    # Create fannie_mae_forms table
    op.create_table(
        "fannie_mae_forms",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("form_name", sa.Text(), nullable=True),
        sa.Column("form_action", sa.Text(), nullable=True),
        sa.Column("form_method", sa.String(length=10), nullable=True),
        sa.Column("form_fields", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("purpose", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["page_id"], ["fannie_mae_pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fannie_mae_forms_id", "fannie_mae_forms", ["id"], unique=False)
    op.create_index("ix_fannie_mae_forms_page_id", "fannie_mae_forms", ["page_id"], unique=False)
    op.create_index("idx_fannie_mae_forms_purpose", "fannie_mae_forms", ["purpose"], unique=False)

    # Create fannie_mae_downloaded_files table
    op.create_table(
        "fannie_mae_downloaded_files",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("original_url", sa.Text(), nullable=False),
        sa.Column("local_file_path", sa.Text(), nullable=False),
        sa.Column("file_type", sa.String(length=20), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column(
            "download_date",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column(
            "last_accessed",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("download_successful", sa.Boolean(), nullable=True, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_fannie_mae_downloaded_files_id",
        "fannie_mae_downloaded_files",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_downloaded_files_original_url",
        "fannie_mae_downloaded_files",
        ["original_url"],
        unique=True,
    )
    op.create_index(
        "ix_fannie_mae_downloaded_files_local_file_path",
        "fannie_mae_downloaded_files",
        ["local_file_path"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_downloaded_files_file_type",
        "fannie_mae_downloaded_files",
        ["file_type"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_downloaded_files_download_date",
        "fannie_mae_downloaded_files",
        ["download_date"],
        unique=False,
    )

    # Create fannie_mae_scraping_sessions table
    op.create_table(
        "fannie_mae_scraping_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("session_name", sa.String(length=100), nullable=True),
        sa.Column(
            "start_time",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_pages", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("successful_pages", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("failed_pages", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("status", sa.String(length=20), nullable=True, server_default="running"),
        sa.Column("error_log", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_fannie_mae_scraping_sessions_id",
        "fannie_mae_scraping_sessions",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_scraping_sessions_start_time",
        "fannie_mae_scraping_sessions",
        ["start_time"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_sessions_status",
        "fannie_mae_scraping_sessions",
        ["status"],
        unique=False,
    )

    # Create fannie_mae_scraping_errors table
    op.create_table(
        "fannie_mae_scraping_errors",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("session_id", sa.String(length=36), nullable=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("error_type", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("http_status_code", sa.Integer(), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(["session_id"], ["fannie_mae_scraping_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_fannie_mae_scraping_errors_id",
        "fannie_mae_scraping_errors",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_scraping_errors_session_id",
        "fannie_mae_scraping_errors",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_scraping_errors_occurred_at",
        "fannie_mae_scraping_errors",
        ["occurred_at"],
        unique=False,
    )
    op.create_index(
        "idx_fannie_mae_errors_type",
        "fannie_mae_scraping_errors",
        ["error_type"],
        unique=False,
    )

    # Create fannie_mae_sitemap_urls table
    op.create_table(
        "fannie_mae_sitemap_urls",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("sitemap_url", sa.Text(), nullable=False),
        sa.Column("page_url", sa.Text(), nullable=False),
        sa.Column("last_modified", sa.DateTime(timezone=True), nullable=True),
        sa.Column("change_frequency", sa.String(length=20), nullable=True),
        sa.Column("priority", sa.DECIMAL(3, 2), nullable=True),
        sa.Column(
            "discovered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fannie_mae_sitemap_urls_id", "fannie_mae_sitemap_urls", ["id"], unique=False)
    op.create_index(
        "ix_fannie_mae_sitemap_urls_sitemap_url",
        "fannie_mae_sitemap_urls",
        ["sitemap_url"],
        unique=False,
    )
    op.create_index(
        "ix_fannie_mae_sitemap_urls_page_url",
        "fannie_mae_sitemap_urls",
        ["page_url"],
        unique=False,
    )


def downgrade() -> None:
    # Drop Fannie Mae tables
    op.drop_index("ix_fannie_mae_sitemap_urls_page_url", table_name="fannie_mae_sitemap_urls")
    op.drop_index("ix_fannie_mae_sitemap_urls_sitemap_url", table_name="fannie_mae_sitemap_urls")
    op.drop_index("ix_fannie_mae_sitemap_urls_id", table_name="fannie_mae_sitemap_urls")
    op.drop_table("fannie_mae_sitemap_urls")

    op.drop_index("idx_fannie_mae_errors_type", table_name="fannie_mae_scraping_errors")
    op.drop_index(
        "ix_fannie_mae_scraping_errors_occurred_at",
        table_name="fannie_mae_scraping_errors",
    )
    op.drop_index(
        "ix_fannie_mae_scraping_errors_session_id",
        table_name="fannie_mae_scraping_errors",
    )
    op.drop_index("ix_fannie_mae_scraping_errors_id", table_name="fannie_mae_scraping_errors")
    op.drop_table("fannie_mae_scraping_errors")

    op.drop_index("idx_fannie_mae_sessions_status", table_name="fannie_mae_scraping_sessions")
    op.drop_index(
        "ix_fannie_mae_scraping_sessions_start_time",
        table_name="fannie_mae_scraping_sessions",
    )
    op.drop_index("ix_fannie_mae_scraping_sessions_id", table_name="fannie_mae_scraping_sessions")
    op.drop_table("fannie_mae_scraping_sessions")

    op.drop_index(
        "ix_fannie_mae_downloaded_files_download_date",
        table_name="fannie_mae_downloaded_files",
    )
    op.drop_index(
        "ix_fannie_mae_downloaded_files_file_type",
        table_name="fannie_mae_downloaded_files",
    )
    op.drop_index(
        "ix_fannie_mae_downloaded_files_local_file_path",
        table_name="fannie_mae_downloaded_files",
    )
    op.drop_index(
        "ix_fannie_mae_downloaded_files_original_url",
        table_name="fannie_mae_downloaded_files",
    )
    op.drop_index("ix_fannie_mae_downloaded_files_id", table_name="fannie_mae_downloaded_files")
    op.drop_table("fannie_mae_downloaded_files")

    op.drop_index("idx_fannie_mae_forms_purpose", table_name="fannie_mae_forms")
    op.drop_index("ix_fannie_mae_forms_page_id", table_name="fannie_mae_forms")
    op.drop_index("ix_fannie_mae_forms_id", table_name="fannie_mae_forms")
    op.drop_table("fannie_mae_forms")

    op.drop_index("idx_fannie_mae_contact_department", table_name="fannie_mae_contact_info")
    op.drop_index("idx_fannie_mae_contact_type", table_name="fannie_mae_contact_info")
    op.drop_index("ix_fannie_mae_contact_info_page_id", table_name="fannie_mae_contact_info")
    op.drop_index("ix_fannie_mae_contact_info_id", table_name="fannie_mae_contact_info")
    op.drop_table("fannie_mae_contact_info")

    op.drop_index("idx_fannie_mae_products_audience", table_name="fannie_mae_products_services")
    op.drop_index("idx_fannie_mae_products_category", table_name="fannie_mae_products_services")
    op.drop_index(
        "ix_fannie_mae_products_services_page_id",
        table_name="fannie_mae_products_services",
    )
    op.drop_index("ix_fannie_mae_products_services_id", table_name="fannie_mae_products_services")
    op.drop_table("fannie_mae_products_services")

    op.drop_index("idx_fannie_mae_financial_data_period", table_name="fannie_mae_financial_data")
    op.drop_index("idx_fannie_mae_financial_data_category", table_name="fannie_mae_financial_data")
    op.drop_index("idx_fannie_mae_financial_data_type", table_name="fannie_mae_financial_data")
    op.drop_index("ix_fannie_mae_financial_data_page_id", table_name="fannie_mae_financial_data")
    op.drop_index("ix_fannie_mae_financial_data_id", table_name="fannie_mae_financial_data")
    op.drop_table("fannie_mae_financial_data")

    op.drop_index("idx_fannie_mae_news_articles_type", table_name="fannie_mae_news_articles")
    op.drop_index("idx_fannie_mae_news_articles_date", table_name="fannie_mae_news_articles")
    op.drop_index("ix_fannie_mae_news_articles_page_id", table_name="fannie_mae_news_articles")
    op.drop_index("ix_fannie_mae_news_articles_id", table_name="fannie_mae_news_articles")
    op.drop_table("fannie_mae_news_articles")

    op.drop_index("ix_fannie_mae_page_documents_page_id", table_name="fannie_mae_page_documents")
    op.drop_index("ix_fannie_mae_page_documents_id", table_name="fannie_mae_page_documents")
    op.drop_table("fannie_mae_page_documents")

    op.drop_index("idx_fannie_mae_page_images_type", table_name="fannie_mae_page_images")
    op.drop_index("ix_fannie_mae_page_images_page_id", table_name="fannie_mae_page_images")
    op.drop_index("ix_fannie_mae_page_images_id", table_name="fannie_mae_page_images")
    op.drop_table("fannie_mae_page_images")

    op.drop_index("idx_fannie_mae_page_links_type", table_name="fannie_mae_page_links")
    op.drop_index("idx_fannie_mae_page_links_target", table_name="fannie_mae_page_links")
    op.drop_index("ix_fannie_mae_page_links_source_page_id", table_name="fannie_mae_page_links")
    op.drop_index("ix_fannie_mae_page_links_id", table_name="fannie_mae_page_links")
    op.drop_table("fannie_mae_page_links")

    op.drop_index("idx_fannie_mae_pages_created_at", table_name="fannie_mae_pages")
    op.drop_index("idx_fannie_mae_pages_scraped_at", table_name="fannie_mae_pages")
    op.drop_index("idx_fannie_mae_pages_section", table_name="fannie_mae_pages")
    op.drop_index("idx_fannie_mae_pages_type", table_name="fannie_mae_pages")
    op.drop_index("ix_fannie_mae_pages_url", table_name="fannie_mae_pages")
    op.drop_index("ix_fannie_mae_pages_id", table_name="fannie_mae_pages")
    op.drop_table("fannie_mae_pages")

    # Drop HousingWire tables
    op.drop_table("housingwire_article_tags")
    op.drop_index("idx_housingwire_articles_published_date", table_name="housingwire_articles")
    op.drop_index("idx_housingwire_articles_category", table_name="housingwire_articles")
    op.drop_index("ix_housingwire_articles_url", table_name="housingwire_articles")
    op.drop_index("ix_housingwire_articles_id", table_name="housingwire_articles")
    op.drop_table("housingwire_articles")

    op.drop_index("ix_housingwire_categories_slug", table_name="housingwire_categories")
    op.drop_index("ix_housingwire_categories_name", table_name="housingwire_categories")
    op.drop_index("ix_housingwire_categories_id", table_name="housingwire_categories")
    op.drop_table("housingwire_categories")

    op.drop_index("ix_housingwire_tags_name", table_name="housingwire_tags")
    op.drop_index("ix_housingwire_tags_id", table_name="housingwire_tags")
    op.drop_table("housingwire_tags")

    # Drop Reggora tables
    op.drop_index("ix_reggora_scraping_progress_url", table_name="reggora_scraping_progress")
    op.drop_index("ix_reggora_scraping_progress_id", table_name="reggora_scraping_progress")
    op.drop_table("reggora_scraping_progress")

    op.drop_index("ix_reggora_scraping_sessions_id", table_name="reggora_scraping_sessions")
    op.drop_table("reggora_scraping_sessions")

    op.drop_index("ix_reggora_scraping_logs_scraped_at", table_name="reggora_scraping_logs")
    op.drop_index("ix_reggora_scraping_logs_url", table_name="reggora_scraping_logs")
    op.drop_index("ix_reggora_scraping_logs_id", table_name="reggora_scraping_logs")
    op.drop_table("reggora_scraping_logs")

    op.drop_index("ix_reggora_links_resource_id", table_name="reggora_links")
    op.drop_index("ix_reggora_links_id", table_name="reggora_links")
    op.drop_table("reggora_links")

    op.drop_index("ix_reggora_images_resource_id", table_name="reggora_images")
    op.drop_index("ix_reggora_images_id", table_name="reggora_images")
    op.drop_table("reggora_images")

    op.drop_index("idx_reggora_resources_scraped_at", table_name="reggora_resources")
    op.drop_index("idx_reggora_resources_category", table_name="reggora_resources")
    op.drop_index("ix_reggora_resources_url", table_name="reggora_resources")
    op.drop_index("ix_reggora_resources_id", table_name="reggora_resources")
    op.drop_table("reggora_resources")
