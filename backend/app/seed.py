"""Demo data relative to today, so dashboards always look alive.

    python -m app.seed            # creates tables if needed and seeds
    python -m app.seed --reset    # drops everything first

Logins (password: password123):
    admin@demo.in      platform admin
    society@demo.in    community admin (Prestige Lakeside)
    rahul@demo.in      coach – Rahul Football Academy (monthly fee; Prestige Lakeside + Brigade Meadows)
    sneha@demo.in      coach – Sneha's Art & Chess Club (Brigade Meadows + Prestige Lakeside)
    priya@demo.in      coach – Priya Dance Studio (12-class package)
    meera@demo.in      coach – Meera Swim School (package + levels)
    puneet@demo.in     parent of Aarav and Diya
    vikram@demo.in     parent of Kabir
"""

import argparse
import random
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database import Base, SessionLocal, engine
from app.models import (
    Activity, Announcement, Attendance, Batch, Child, ClassSession, CoachCommunity, CoachProfile, CoachReview, Community, Counter,
    CommunityMember, Enrollment, Facility, FeePlan, Invoice, ParentChild, Payment, PaymentAllocation,
    ProgressLevel, StudentProgress, User, UserRole,
)
from app.models.enums import (
    AttendanceStatus, CoachApproval, FeePlanType, PaymentStatus, Role, SessionStatus, VerificationStatus,
)

PW = "password123"
EXTRA_FAMILIES = [
    ("Rohan Gupta", "Anjali Gupta"), ("Ishaan Verma", "Karan Verma"), ("Myra Kapoor", "Neha Kapoor"),
    ("Arjun Pillai", "Suresh Pillai"), ("Vihaan Joshi", "Pooja Joshi"), ("Zoya Khan", "Imran Khan"),
    ("Reyansh Bose", "Ritu Bose"), ("Ira Nair", "Deepa Nair"), ("Anika Rao", "Sanjay Rao"),
    ("Kiara Mehta", "Priyanka Mehta"), ("Sara Thomas", "Joseph Thomas"), ("Aadhya Iyer", "Lakshmi Iyer"),
    ("Dev Malhotra", "Rajiv Malhotra"), ("Tara Sen", "Moumita Sen"), ("Kabir Das", "Arnab Das"),
]
_PW_HASH: str | None = None


def _user(db, email, name, *roles, community=None, phone=None):
    global _PW_HASH
    _PW_HASH = _PW_HASH or hash_password(PW)
    u = User(email=email, full_name=name, password_hash=_PW_HASH, phone=phone)
    u.roles = [UserRole(role=r, community_id=community.id if r == Role.COMMUNITY_ADMIN else None) for r in roles]
    db.add(u)
    db.flush()
    if community:
        db.add(CommunityMember(community_id=community.id, user_id=u.id))
    return u


def _coach(db, user, name, community, payee_names, vpa, bg=VerificationStatus.NOT_STARTED):
    c = CoachProfile(user_id=user.id, display_name=name, upi_payee_names=",".join(payee_names), upi_vpa=vpa,
                     approval_status=CoachApproval.APPROVED, experience_years=6,
                     identity_verification=VerificationStatus.VERIFIED,
                     qualification_verification=VerificationStatus.VERIFIED, background_check=bg)
    c.communities = [CoachCommunity(community_id=community.id, approval_status=CoachApproval.APPROVED)]
    db.add(c)
    db.flush()
    return c


def seed(db: Session, today: date | None = None, extra_families: bool = False) -> dict:
    today = today or date.today()
    now = datetime.now(timezone.utc)
    community = Community(name="Prestige Lakeside", city="Bengaluru", pincode="560066")
    db.add(community)
    db.flush()
    db.add_all([Facility(community_id=community.id, name=n) for n in ("Swimming pool", "Football turf", "Multipurpose hall")])

    _user(db, "admin@demo.in", "Platform Admin", Role.PLATFORM_ADMIN, phone="9800000021")
    _user(db, "society@demo.in", "Society Office", Role.COMMUNITY_ADMIN, Role.PARENT, community=community, phone="9800000020")
    rahul_u = _user(db, "rahul@demo.in", "Rahul Menon", Role.COACH, community=community, phone="9800000001")
    priya_u = _user(db, "priya@demo.in", "Priya Nair", Role.COACH, community=community, phone="9800000002")
    meera_u = _user(db, "meera@demo.in", "Meera Rao", Role.COACH, community=community, phone="9800000003")
    puneet = _user(db, "puneet@demo.in", "Puneet Sharma", Role.PARENT, community=community, phone="9800000010")
    vikram = _user(db, "vikram@demo.in", "Vikram Iyer", Role.PARENT, community=community, phone="9800000011")

    football, dance, swimming = (Activity(name="Football"), Activity(name="Dance", category="arts"),
                                 Activity(name="Swimming"))
    db.add_all([football, dance, swimming])
    db.flush()

    rahul = _coach(db, rahul_u, "Rahul Football Academy", community, ["Rahul Football Academy", "Rahul Menon"],
                   "rahulfootball@okaxis", bg=VerificationStatus.VERIFIED)
    priya = _coach(db, priya_u, "Priya Dance Studio", community, ["Priya Nair", "Priya Dance Studio"], "priyanair@ybl")
    meera = _coach(db, meera_u, "Meera Swim School", community, ["Meera Rao", "Meera Swim School"], "meeraswim@oksbi")

    fb_plan = FeePlan(coach_id=rahul.id, name="Monthly", plan_type=FeePlanType.MONTHLY, amount_paise=200000)
    dn_plan = FeePlan(coach_id=priya.id, name="12-class pack", plan_type=FeePlanType.PACKAGE, amount_paise=240000,
                      classes_included=12, validity_days=60)
    sw_plan = FeePlan(coach_id=meera.id, name="10-class pack", plan_type=FeePlanType.PACKAGE, amount_paise=250000,
                      classes_included=10, validity_days=45)
    db.add_all([fb_plan, dn_plan, sw_plan])
    db.flush()

    fb = Batch(coach_id=rahul.id, community_id=community.id, activity_id=football.id, default_fee_plan_id=fb_plan.id,
               name="Football juniors (6-9)", min_age=6, max_age=9, capacity=16, days_of_week=[0, 2, 4],
               start_time=time(17, 0), end_time=time(18, 0), venue="Football turf")
    dn = Batch(coach_id=priya.id, community_id=community.id, activity_id=dance.id, default_fee_plan_id=dn_plan.id,
               name="Bollywood dance kids", min_age=5, max_age=10, capacity=12, days_of_week=[1, 3],
               start_time=time(18, 0), end_time=time(19, 0), venue="Multipurpose hall")
    sw = Batch(coach_id=meera.id, community_id=community.id, activity_id=swimming.id, default_fee_plan_id=sw_plan.id,
               name="Swimming beginners", min_age=5, max_age=12, capacity=8, days_of_week=[5, 6],
               start_time=time(7, 0), end_time=time(8, 0), venue="Swimming pool")
    db.add_all([fb, dn, sw])

    # A second society, so society choice matters: Rahul coaches in both; Sneha runs art and chess there.
    brigade = Community(name="Brigade Meadows", city="Bengaluru", pincode="560082")
    whitefield = Community(name="Sobha Dream Acres", city="Bengaluru", pincode="560087")
    db.add_all([brigade, whitefield] + [Community(name=n, city=c, pincode=p) for n, c, p in [
        ("Amanora Park Town", "Pune", "411028"), ("Magarpatta City", "Pune", "411013"),
        ("Kumar Primus", "Pune", "411045"), ("My Home Avatar", "Hyderabad", "500032"),
        ("Aparna Sarovar", "Hyderabad", "500019"), ("Lodha Meridian", "Hyderabad", "500072")]])
    db.flush()
    rahul.communities.append(CoachCommunity(community_id=brigade.id, approval_status=CoachApproval.APPROVED))
    sneha_u = _user(db, "sneha@demo.in", "Sneha Kapoor", Role.COACH, community=brigade, phone="9800000004")
    sneha = _coach(db, sneha_u, "Sneha's Art & Chess Club", brigade, ["Sneha Kapoor"], "snehaart@okicici")
    sneha.communities.append(CoachCommunity(community_id=community.id, approval_status=CoachApproval.APPROVED))
    art, chess = Activity(name="Art", category="arts"), Activity(name="Chess", category="mind")
    db.add_all([art, chess])
    db.flush()
    art_plan = FeePlan(coach_id=sneha.id, name="Monthly", plan_type=FeePlanType.MONTHLY, amount_paise=180000)
    chess_plan = FeePlan(coach_id=sneha.id, name="8-class pack", plan_type=FeePlanType.PACKAGE, amount_paise=200000,
                         classes_included=8)
    db.add_all([art_plan, chess_plan])
    db.flush()
    sneha_batches = [
        Batch(coach_id=sneha.id, community_id=community.id, activity_id=art.id, default_fee_plan_id=art_plan.id,
              name="Sketch & paint (5-9)", min_age=5, max_age=9, capacity=12, days_of_week=[2],
              start_time=time(16, 30), end_time=time(17, 30), venue="Clubhouse art room"),
        Batch(coach_id=sneha.id, community_id=brigade.id, activity_id=chess.id, default_fee_plan_id=chess_plan.id,
              name="Chess beginners (6-12)", min_age=6, max_age=12, capacity=10, days_of_week=[5],
              start_time=time(10, 0), end_time=time(11, 0), venue="Brigade Meadows library"),
        Batch(coach_id=sneha.id, community_id=brigade.id, activity_id=art.id, default_fee_plan_id=art_plan.id,
              name="Weekend art club", min_age=6, max_age=12, capacity=15, days_of_week=[6],
              start_time=time(11, 0), end_time=time(12, 30), venue="Brigade Meadows clubhouse"),
    ]
    db.add_all(sneha_batches)
    db.flush()
    for b in sneha_batches:  # upcoming schedule only
        for k in range(28):
            d = today + timedelta(days=k)
            if d.weekday() in b.days_of_week:
                db.add(ClassSession(batch_id=b.id, session_date=d, start_time=b.start_time, end_time=b.end_time))
    db.flush()

    aarav = Child(full_name="Aarav Sharma", date_of_birth=date(today.year - 8, 3, 14), school_grade="3")
    diya = Child(full_name="Diya Sharma", date_of_birth=date(today.year - 6, 7, 2), school_grade="1")
    kabir = Child(full_name="Kabir Iyer", date_of_birth=date(today.year - 7, 1, 20), school_grade="2")
    db.add_all([aarav, diya, kabir])
    db.flush()
    db.add_all([ParentChild(parent_id=puneet.id, child_id=aarav.id), ParentChild(parent_id=puneet.id, child_id=diya.id),
                ParentChild(parent_id=vikram.id, child_id=kabir.id)])

    start = (today.replace(day=1) - timedelta(days=1)).replace(day=1)  # first of last month
    e_aarav_fb = Enrollment(child_id=aarav.id, batch_id=fb.id, fee_plan_id=fb_plan.id, start_date=start)
    e_aarav_sw = Enrollment(child_id=aarav.id, batch_id=sw.id, fee_plan_id=sw_plan.id, start_date=start)
    e_diya_dn = Enrollment(child_id=diya.id, batch_id=dn.id, fee_plan_id=dn_plan.id, start_date=start)
    e_kabir_fb = Enrollment(child_id=kabir.id, batch_id=fb.id, fee_plan_id=fb_plan.id, start_date=start)
    db.add_all([e_aarav_fb, e_aarav_sw, e_diya_dn, e_kabir_fb])
    db.flush()

    # Sessions from `start` to three weeks ahead; attendance for the past.
    pattern = {e_aarav_fb.id: "PPAPPPPEPP", e_kabir_fb.id: "PAPAAAPPPA", e_aarav_sw.id: "PPPPAPPP",
               e_diya_dn.id: "PPPPPPAPPP"}
    enr_by_batch = {fb.id: [e_aarav_fb, e_kabir_fb], sw.id: [e_aarav_sw], dn.id: [e_diya_dn]}
    extras = []  # (enrollment, parent, coach, coach_user, plan) for the richer investor demo
    if extra_families:
        rnd = random.Random(7)
        for child_name, parent_name, batch, plan, coach, coach_u in [
            (c, pn, b, pl, co, cu) for (c, pn), (b, pl, co, cu) in zip(EXTRA_FAMILIES, (
                [(fb, fb_plan, rahul, rahul_u)] * 8 + [(dn, dn_plan, priya, priya_u)] * 4 + [(sw, sw_plan, meera, meera_u)] * 3))]:
            slug = parent_name.split()[0].lower()
            parent = _user(db, f"{slug}@demo.in", parent_name, Role.PARENT, community=community,
                           phone=f"98450{10000 + len(extras) * 37:05d}")
            kid = Child(full_name=child_name, date_of_birth=date(today.year - rnd.randint(6, 9), rnd.randint(1, 12), 10))
            db.add(kid)
            db.flush()
            db.add(ParentChild(parent_id=parent.id, child_id=kid.id))
            e = Enrollment(child_id=kid.id, batch_id=batch.id, fee_plan_id=plan.id, start_date=start)
            db.add(e)
            db.flush()
            pattern[e.id] = "".join(rnd.choice("PPPPPPPAE") for _ in range(10))
            enr_by_batch[batch.id].append(e)
            extras.append((e, parent, coach, coach_u, plan))
    counters = {k: 0 for k in pattern}
    coach_user = {fb.id: rahul_u.id, dn.id: priya_u.id, sw.id: meera_u.id}
    cancelled_one = False
    d = start
    while d <= today + timedelta(days=21):
        for b in (fb, dn, sw):
            if d.weekday() not in b.days_of_week:
                continue
            s = ClassSession(batch_id=b.id, session_date=d, start_time=b.start_time, end_time=b.end_time)
            db.add(s)
            if d < today:
                if b is fb and not cancelled_one and d >= today.replace(day=1):
                    s.status, s.cancellation_reason, cancelled_one = SessionStatus.CANCELLED, "Rain – turf waterlogged", True
                    continue
                s.status = SessionStatus.CONDUCTED
                db.flush()
                for e in enr_by_batch[b.id]:
                    p = pattern[e.id]
                    code = p[counters[e.id] % len(p)]
                    counters[e.id] += 1
                    st = {"P": AttendanceStatus.PRESENT, "A": AttendanceStatus.ABSENT, "E": AttendanceStatus.EXCUSED}[code]
                    db.add(Attendance(session_id=s.id, enrollment_id=e.id, status=st, marked_by=coach_user[b.id], marked_at=now))
        d += timedelta(days=1)
    db.flush()

    # Billing: last month's football fee paid, this month's pending; packages.
    last_m, this_m = start, today.replace(day=1)
    n = iter(range(1, 500))

    def inv(enr, coach, user, desc, amount, due, classes=None, ps=None, pe=None):
        i = Invoice(number=f"INV-{today.year}-{next(n):06d}", enrollment_id=enr.id, child_id=enr.child_id,
                    coach_id=coach.id, fee_plan_id=enr.fee_plan_id, description=desc, amount_paise=amount,
                    classes_included=classes, due_date=due, issued_by=user.id, period_start=ps, period_end=pe)
        db.add(i)
        db.flush()
        return i

    nxt_m = (this_m + timedelta(days=32)).replace(day=1)
    i1 = inv(e_aarav_fb, rahul, rahul_u, f"{last_m:%B %Y} fee", 200000, last_m + timedelta(days=4), ps=last_m,
             pe=this_m - timedelta(days=1))
    inv(e_aarav_fb, rahul, rahul_u, f"{this_m:%B %Y} fee", 200000, this_m + timedelta(days=14), ps=this_m,
        pe=nxt_m - timedelta(days=1))
    i3 = inv(e_kabir_fb, rahul, rahul_u, f"{last_m:%B %Y} fee", 200000, last_m + timedelta(days=4), ps=last_m,
             pe=this_m - timedelta(days=1))
    inv(e_kabir_fb, rahul, rahul_u, f"{this_m:%B %Y} fee", 200000, this_m + timedelta(days=4), ps=this_m,
        pe=nxt_m - timedelta(days=1))
    i5 = inv(e_diya_dn, priya, priya_u, "12-class dance pack", 240000, start + timedelta(days=3), classes=12)
    i6 = inv(e_aarav_sw, meera, meera_u, "10-class swim pack", 250000, start + timedelta(days=3), classes=10)
    inv(e_aarav_sw, meera, meera_u, "10-class swim pack (renewal)", 250000, today + timedelta(days=7), classes=10)

    rc = iter(range(1, 500))

    def pay(coach, payer, amount, ref, on, allocs, status=PaymentStatus.VERIFIED, verifier=None):
        p = Payment(coach_id=coach.id, payer_id=payer.id, amount_paise=amount, reference=ref, paid_on=on,
                    status=status, recorded_by=payer.id)
        if status == PaymentStatus.VERIFIED:
            p.verified_by, p.verified_at, p.receipt_number = verifier.id, now, f"RCPT-{today.year}-{next(rc):06d}"
        p.allocations = [PaymentAllocation(invoice_id=i.id, amount_paise=a) for i, a in allocs]
        db.add(p)

    pay(rahul, puneet, 200000, "434512340001", last_m + timedelta(days=2), [(i1, 200000)], verifier=rahul_u)
    pay(rahul, vikram, 100000, "434512340002", last_m + timedelta(days=6), [(i3, 100000)], verifier=rahul_u)  # partial
    pay(priya, puneet, 240000, "434512340003", start + timedelta(days=1), [(i5, 240000)], verifier=priya_u)
    pay(meera, puneet, 250000, "434512340004", start + timedelta(days=1), [(i6, 250000)], verifier=meera_u)

    # Extra families: last month paid, this month mostly paid, a few pending.
    for idx, (e, parent, coach, coach_u, plan) in enumerate(extras):
        if plan.plan_type == FeePlanType.MONTHLY:
            a = inv(e, coach, coach_u, f"{last_m:%B %Y} fee", plan.amount_paise, last_m + timedelta(days=4),
                    ps=last_m, pe=this_m - timedelta(days=1))
            pay(coach, parent, plan.amount_paise, f"4345{70000000 + idx * 2:08d}", last_m + timedelta(days=3),
                [(a, plan.amount_paise)], verifier=coach_u)
            b = inv(e, coach, coach_u, f"{this_m:%B %Y} fee", plan.amount_paise, this_m + timedelta(days=4),
                    ps=this_m, pe=nxt_m - timedelta(days=1))
            if idx % 3 != 2:
                pay(coach, parent, plan.amount_paise, f"4345{70000001 + idx * 2:08d}", this_m + timedelta(days=2),
                    [(b, plan.amount_paise)], verifier=coach_u)
        else:
            a = inv(e, coach, coach_u, plan.name, plan.amount_paise, start + timedelta(days=3),
                    classes=plan.classes_included)
            pay(coach, parent, plan.amount_paise, f"4345{80000000 + idx:08d}", start + timedelta(days=2),
                [(a, plan.amount_paise)], verifier=coach_u)

    # Swimming progress ladder.
    levels = [ProgressLevel(coach_id=meera.id, activity_id=swimming.id, rank=r, name=nm, skill=sk) for r, nm, sk in [
        (0, "Beginner", "Water confidence"), (1, "Level 1", "Floating"), (2, "Level 2", "Basic kicking"),
        (3, "Level 3", "Freestyle basics"), (4, "Level 4", "Advanced strokes")]]
    db.add_all(levels)
    db.flush()
    db.add_all([
        StudentProgress(enrollment_id=e_aarav_sw.id, level_id=levels[1].id, assessed_on=start + timedelta(days=10),
                        score=70, skills_achieved=["Floating"], skills_pending=["Kicking"], recorded_by=meera_u.id),
        StudentProgress(enrollment_id=e_aarav_sw.id, level_id=levels[2].id, assessed_on=today - timedelta(days=3),
                        score=78, skills_achieved=["Basic kicking"], skills_pending=["Freestyle breathing"],
                        coach_comment="Confident in deep water now.", next_assessment_on=today + timedelta(days=24),
                        recorded_by=meera_u.id),
    ])
    db.add_all([
        CoachReview(coach_id=rahul.id, parent_id=puneet.id, rating=5, comment="Aarav loves the sessions. Very punctual."),
        CoachReview(coach_id=rahul.id, parent_id=vikram.id, rating=4, comment="Good coaching; wish there were weekend batches."),
        CoachReview(coach_id=meera.id, parent_id=puneet.id, rating=5, comment="Patient with beginners. Aarav is swimming confidently."),
        CoachReview(coach_id=priya.id, parent_id=puneet.id, rating=4, comment=None),
    ])
    db.add_all([Counter(name=f"INV-{today.year}", value=next(n) - 1),
                Counter(name=f"RCPT-{today.year}", value=next(rc) - 1)])
    db.add(Announcement(coach_id=rahul.id, batch_id=fb.id, title="Inter-apartment friendly on Sunday",
                        body="Juniors play Brigade Meadows at 8am. Please bring whites.", created_by=rahul_u.id))
    db.commit()
    return {"community_id": community.id, "parent_id": puneet.id, "aarav_id": aarav.id, "diya_id": diya.id,
            "kabir_id": kabir.id, "rahul_coach_id": rahul.id, "football_batch_id": fb.id}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--small", action="store_true", help="only the core demo families (as in the tests)")
    args = ap.parse_args()
    import app.models  # noqa: F401

    if args.reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.query(User).first():
            print("Database already has data; use --reset to start over.")
            return
        ids = seed(db, extra_families=not args.small)
    print("Seeded demo data:", ids)
    print(__doc__.split("Logins")[1])


if __name__ == "__main__":
    main()
