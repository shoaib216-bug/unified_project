"""add unified academic tables

Revision ID: unified_001
Revises: 
Create Date: 2026-02-02
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = 'unified_001'
down_revision = None # Set this to your previous revision ID if you have one
branch_labels = None
depends_on = None

def upgrade():
    # 1. SUBJECTS TABLE (Multi-college ready)
    op.create_table('subjects',
        sa.Column('sub_code', sa.String(length=50), nullable=False),
        sa.Column('college_id', sa.Integer(), nullable=False), # Added for isolation
        sa.Column('sub_name', sa.String(length=255), nullable=False),
        sa.Column('branch', sa.String(length=50), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('semester', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['college_id'], ['colleges.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('sub_code', 'college_id')
    )

    # 2. MARKS TABLE (Highly detailed from Project 1)
    op.create_table('marks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('college_id', sa.Integer(), nullable=False),
        sa.Column('student_id', sa.Integer(), nullable=False),
        sa.Column('sub_code', sa.String(length=50), nullable=False),
        sa.Column('mid1', sa.Float(), nullable=True),
        sa.Column('mid2', sa.Float(), nullable=True),
        sa.Column('internal', sa.Float(), nullable=True),
        sa.Column('end_sem', sa.Float(), nullable=True),
        sa.Column('attendance_pct', sa.Float(), nullable=True),
        sa.Column('total', sa.Float(), nullable=True),
        sa.Column('semester', sa.Integer(), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('subject_score', sa.Float(), nullable=True),
        sa.Column('risk', sa.String(length=10), nullable=True),
        sa.Column('mid_fail', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('backlog', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('eligible_for_endsem', sa.Boolean(), nullable=True),
        sa.Column('updated_on', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['college_id'], ['colleges.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['student_id'], ['students.student_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('student_id', 'sub_code', 'semester', name='uix_student_subject_sem')
    )

    # 3. UPLOADED FILES TRACKER
    op.create_table('uploaded_files',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('college_id', sa.Integer(), nullable=False),
        sa.Column('file_name', sa.String(length=255), nullable=False),
        sa.Column('original_file_name', sa.String(length=255), nullable=False),
        sa.Column('exam_type', sa.String(length=20), nullable=False),
        sa.Column('uploaded_by', sa.Integer(), nullable=False),
        sa.Column('uploaded_on', sa.DateTime(), nullable=True),
        sa.Column('note', sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(['college_id'], ['colleges.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )

def downgrade():
    op.drop_table('uploaded_files')
    op.drop_table('marks')
    op.drop_table('subjects')