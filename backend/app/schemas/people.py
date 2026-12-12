from datetime import date

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import Role
from app.schemas.common import ORM


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=120)
    phone: str | None = None
    roles: list[Role] = Field(default_factory=lambda: [Role.PARENT])
    community_id: str | None = None
    whatsapp_opt_in: bool = True


class OtpRequestIn(BaseModel):
    phone: str


class OtpVerifyIn(BaseModel):
    phone: str
    code: str


class OtpVerifyOut(BaseModel):
    new_user: bool
    access_token: str | None = None
    token_type: str = "bearer"
    signup_token: str | None = None
    full_name: str | None = None


class OtpRegisterIn(BaseModel):
    signup_token: str
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr | None = None
    roles: list[Role] = Field(default_factory=lambda: [Role.PARENT])
    community_id: str | None = None
    whatsapp_opt_in: bool = True


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: str
    email: str | None
    full_name: str
    phone: str | None
    roles: list[str] = []
    whatsapp_opt_in: bool = True


class CommunityIn(BaseModel):
    name: str
    address: str | None = None
    city: str | None = None
    pincode: str | None = None


class CommunityOut(ORM, CommunityIn):
    id: str


class MemberIn(BaseModel):
    user_id: str | None = None
    email: str | None = None
    phone: str | None = None
    full_name: str | None = Field(default=None, description="Needed to invite someone not yet on the app")
    unit_number: str | None = None
    role: Role | None = None


class MeUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = None
    whatsapp_opt_in: bool | None = None


class CoachProfileUpdate(BaseModel):
    display_name: str | None = None
    bio: str | None = None
    experience_years: int | None = None
    qualifications: str | None = None
    upi_payee_names: list[str] | None = None
    upi_vpa: str | None = None


class ChildIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    date_of_birth: date | None = None
    school_grade: str | None = None
    notes: str | None = None
    photo_consent: bool = False
    relationship_label: str = "parent"


class ChildUpdate(BaseModel):
    full_name: str | None = None
    date_of_birth: date | None = None
    school_grade: str | None = None
    notes: str | None = None
    photo_consent: bool | None = None


class ChildOut(ORM):
    id: str
    full_name: str
    date_of_birth: date | None
    school_grade: str | None
    notes: str | None
    photo_consent: bool


class GuardianIn(BaseModel):
    email: EmailStr
    relationship_label: str = "guardian"


class CoachProfileIn(BaseModel):
    display_name: str
    bio: str | None = None
    experience_years: int | None = None
    qualifications: str | None = None
    upi_payee_names: list[str] = Field(default_factory=list,
                                       description="Names that appear as payee on UPI screenshots")
    upi_vpa: str | None = None
    community_ids: list[str] = Field(default_factory=list)


class CoachProfileOut(ORM):
    id: str
    user_id: str
    display_name: str
    bio: str | None
    experience_years: int | None
    qualifications: str | None
    upi_vpa: str | None
    approval_status: str
    identity_verification: str
    qualification_verification: str
    background_check: str


class CoachApprovalIn(BaseModel):
    approval_status: str
    identity_verification: str | None = None
    qualification_verification: str | None = None
    background_check: str | None = None
