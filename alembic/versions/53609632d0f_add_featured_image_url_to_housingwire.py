"""add_featured_image_url_to_housingwire

Revision ID: 53609632d0f
Revises: drop_scraped_data
Create Date: 2025-12-09 03:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "53609632d0f"
down_revision: Union[str, None] = "drop_scraped_data"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add featured_image_url column to housingwire_articles table."""
    op.add_column(
        "housingwire_articles",
        sa.Column("featured_image_url", sa.String(length=1000), nullable=True),
    )


def downgrade() -> None:
    """Remove featured_image_url column from housingwire_articles table."""
    op.drop_column("housingwire_articles", "featured_image_url")
