"""Schema kartu ringkasan baseline di halaman Digital Twin (DIG-40, DIG-175)."""

from datetime import date

from pydantic import BaseModel, Field

from app.modules.data.enums import ProjectStatus


class ActiveProject(BaseModel):
    project_id: str
    project_name: str
    status: ProjectStatus
    priority_rank: int
    target_launch_date: date


class LateProject(ActiveProject):
    projected_finish: date = Field(description="Proyeksi selesai, lihat aturan di endpoint")
    days_late: int = Field(description="Hari kalender dari target_launch_date ke proyeksi")
    open_tasks: int
    late_open_tasks: int = Field(description="Task belum ditutup yang sudah lewat planned_finish")


class MultiRoleResource(BaseModel):
    resource_id: str
    resource_name: str
    primary_role_id: str
    secondary_role_ids: list[str]
    other_active_roles: list[str] = Field(
        description=(
            "role_in_task berbeda dari peran utama pada penugasan aktif task yang belum ditutup"
        )
    )


class ProjectCard(BaseModel):
    count: int
    items: list[ActiveProject]


class LateProjectCard(BaseModel):
    count: int
    items: list[LateProject]


class MultiRoleCard(BaseModel):
    count: int
    items: list[MultiRoleResource]


class OverloadedResource(BaseModel):
    resource_id: str
    resource_name: str
    primary_role_id: str
    rli: float
    category: str = Field(description="Kode kategori RLI, misalnya overload atau overload_berat")


class OverloadCard(BaseModel):
    """Anggota dengan RLI > ambang overload pada minggu berjalan (DIG-40, memakai DIG-187)."""

    count: int
    week_start: date = Field(description="Senin minggu berjalan yang dihitung")
    resources: int = Field(description="Jumlah anggota yang sudah bergabung pada minggu itu")
    formula_version: str
    provisional: bool
    items: list[OverloadedResource]


class BaselineSummary(BaseModel):
    as_of: date
    active_projects: ProjectCard
    late_projects: LateProjectCard
    overloaded_resources: OverloadCard
    multi_role_resources: MultiRoleCard
