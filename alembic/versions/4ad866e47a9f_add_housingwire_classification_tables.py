"""add_housingwire_classification_tables

Revision ID: 4ad866e47a9f
Revises: 53609632d0f
Create Date: 2025-12-17 17:06:52.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4ad866e47a9f"
down_revision: Union[str, None] = "53609632d0f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create housingwire_classification_config table
    op.create_table(
        "housingwire_classification_config",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("config_type", sa.String(length=50), nullable=False),
        sa.Column("config_key", sa.String(length=100), nullable=False),
        sa.Column("base_weight", sa.DECIMAL(5, 2), nullable=True),
        sa.Column("modifier", sa.DECIMAL(5, 2), nullable=True),
        sa.Column("multiplier", sa.DECIMAL(5, 2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("config_type", "config_key", name="uq_classification_config_type_key"),
    )
    op.create_index(
        op.f("ix_housingwire_classification_config_id"), "housingwire_classification_config", ["id"], unique=False
    )

    # Create housingwire_keyword_mappings table
    op.create_table(
        "housingwire_keyword_mappings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("main_category", sa.String(length=200), nullable=False),
        sa.Column("subcategory", sa.String(length=200), nullable=False),
        sa.Column("subcategory_variants", sa.String(length=500), nullable=True),
        sa.Column("keyword_phrase", sa.String(length=500), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("relevance", sa.String(length=50), nullable=False),
        sa.Column("match_type", sa.String(length=20), nullable=False),
        sa.Column("polarity", sa.String(length=20), nullable=False),
        sa.Column("base_weight", sa.DECIMAL(5, 2), nullable=False),
        sa.Column("modifier", sa.DECIMAL(5, 2), nullable=False),
        sa.Column("multiplier", sa.DECIMAL(5, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_housingwire_keyword_mappings_id"), "housingwire_keyword_mappings", ["id"], unique=False)
    op.create_index(
        "idx_keyword_mappings_main_category", "housingwire_keyword_mappings", ["main_category"], unique=False
    )
    op.create_index("idx_keyword_mappings_subcategory", "housingwire_keyword_mappings", ["subcategory"], unique=False)
    op.create_index(
        "idx_keyword_mappings_keyword_phrase", "housingwire_keyword_mappings", ["keyword_phrase"], unique=False
    )
    op.create_index("idx_keyword_mappings_match_type", "housingwire_keyword_mappings", ["match_type"], unique=False)

    # Create housingwire_article_classifications table
    op.create_table(
        "housingwire_article_classifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("article_id", sa.Integer(), nullable=False),
        sa.Column("main_category", sa.String(length=200), nullable=False),
        sa.Column("subcategory", sa.String(length=200), nullable=False),
        sa.Column("confidence_score", sa.DECIMAL(5, 2), nullable=False),
        sa.Column("keyword_matches", postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column("classification_method", sa.String(length=50), nullable=False, server_default="weighted_algorithm"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["article_id"], ["housingwire_articles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_housingwire_article_classifications_id"), "housingwire_article_classifications", ["id"], unique=False
    )
    op.create_index(
        "idx_article_classifications_article_id", "housingwire_article_classifications", ["article_id"], unique=False
    )
    op.create_index(
        "idx_article_classifications_main_category",
        "housingwire_article_classifications",
        ["main_category"],
        unique=False,
    )
    op.create_index(
        "idx_article_classifications_subcategory", "housingwire_article_classifications", ["subcategory"], unique=False
    )
    op.create_index(
        "idx_article_classifications_confidence_score",
        "housingwire_article_classifications",
        ["confidence_score"],
        unique=False,
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_index("idx_article_classifications_confidence_score", table_name="housingwire_article_classifications")
    op.drop_index("idx_article_classifications_subcategory", table_name="housingwire_article_classifications")
    op.drop_index("idx_article_classifications_main_category", table_name="housingwire_article_classifications")
    op.drop_index("idx_article_classifications_article_id", table_name="housingwire_article_classifications")
    op.drop_index(op.f("ix_housingwire_article_classifications_id"), table_name="housingwire_article_classifications")
    op.drop_table("housingwire_article_classifications")

    op.drop_index("idx_keyword_mappings_match_type", table_name="housingwire_keyword_mappings")
    op.drop_index("idx_keyword_mappings_keyword_phrase", table_name="housingwire_keyword_mappings")
    op.drop_index("idx_keyword_mappings_subcategory", table_name="housingwire_keyword_mappings")
    op.drop_index("idx_keyword_mappings_main_category", table_name="housingwire_keyword_mappings")
    op.drop_index(op.f("ix_housingwire_keyword_mappings_id"), table_name="housingwire_keyword_mappings")
    op.drop_table("housingwire_keyword_mappings")

    op.drop_index(op.f("ix_housingwire_classification_config_id"), table_name="housingwire_classification_config")
    op.drop_table("housingwire_classification_config")
