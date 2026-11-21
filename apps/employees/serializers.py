"""Serializers for the Employees app."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from apps.accounts.models import SignupRequest, AccessRole
from apps.core.permissions import can

from .models import Company, Department, Designation, Employee, EmployeeAction, EmployeeDocument, JobGrade, next_employee_number

User = get_user_model()

# Arabic-Indic and Persian digits are taken as the same digits
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def set_unit_head(employee, head: bool):
    """Make the employee the head of their unit (replacing the current one), or step them down."""
    from .hierarchy import promote_head

    unit = employee.department
    if head and unit.head_id != employee.user_id:
        unit.head = employee.user
        unit.save(update_fields=["head", "updated_at"])
        promote_head(employee.user)
    elif not head and unit.head_id == employee.user_id:
        unit.head = None
        unit.save(update_fields=["head", "updated_at"])


def clean_phone(value):
    """A phone number is digits only."""
    value = (value or "").strip().translate(_DIGITS)
    if value and not (value.isascii() and value.isdigit()):
        raise serializers.ValidationError("A phone number may contain digits only.")
    return value

# Fields only HR may see (hidden from managers browsing their team)
SENSITIVE_FIELDS = (
    "national_id", "bank_name", "bank_account_number", "bank_branch", "base_salary",
    "social_insurance_number", "insurable_wage", "is_insured", "is_tax_exempt",
    "payroll_policy", "payroll_policy_name",
)


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ["id", "name", "registration_number", "address", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class DepartmentSerializer(serializers.ModelSerializer):
    head_name = serializers.CharField(source="head.get_full_name", read_only=True, default=None)
    parent_name = serializers.CharField(source="parent.display_name", read_only=True, default=None)
    parent_kind = serializers.CharField(source="parent.kind", read_only=True, default=None)
    employee_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Department
        fields = [
            "id", "company", "name", "name_en", "code", "description", "kind", "head", "head_name",
            "parent", "parent_name", "parent_kind", "is_active", "employee_count", "created_at",
        ]
        read_only_fields = ["id", "created_at"]
        # checked case-insensitively below, with a readable message
        extra_kwargs = {"name": {"validators": []}, "code": {"validators": []}}

    def to_representation(self, instance):
        # `name` is what to show (English when asked for and given); `name_base` is what was typed
        data = super().to_representation(instance)
        data["name_base"], data["name"] = instance.name, instance.display_name
        return data

    def validate_code(self, value):
        value = value.strip().upper()
        # it prefixes the unit's employee codes (ITD-00042), so no dash, space or Arabic letters
        if not value.replace("_", "").isascii() or not value.replace("_", "").isalnum():
            raise serializers.ValidationError("Use English letters and digits only.")
        return value

    def validate(self, attrs):
        others = Department.objects.exclude(pk=getattr(self.instance, "pk", None))
        errors = {}
        if "name" in attrs and others.filter(name__iexact=attrs["name"].strip()).exists():
            errors["name"] = "A department with this name already exists."
        if "code" in attrs and others.filter(code__iexact=attrs["code"]).exists():
            errors["code"] = "A department with this code already exists."
        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        kind = attrs.get("kind", getattr(self.instance, "kind", Department.Kind.DEPARTMENT))
        # the tree runs sector → directorate → department: a unit sits under a higher kind
        if parent is not None and Department.RANK[parent.kind] <= Department.RANK[kind]:
            errors["parent"] = "A unit can only sit under a higher level (department → directorate → sector)."
        if self.instance is not None and "kind" in attrs and self.instance.sub_departments.exists():
            low = [d.name for d in self.instance.sub_departments.all() if Department.RANK[d.kind] >= Department.RANK[kind]]
            if low:
                errors["kind"] = f"These units under it would be at the same level or higher: {', '.join(low)}."
        parent = attrs.get("parent")
        if parent is not None and self.instance is not None:
            node = parent
            while node is not None:  # no loops: a department can't sit under itself
                if node.pk == self.instance.pk:
                    errors["parent"] = "A department can't be under itself or one of its sub-departments."
                    break
                node = node.parent
        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def save(self, **kwargs):
        unit = super().save(**kwargs)
        from .hierarchy import promote_head

        promote_head(unit.head)
        return unit


class JobGradeSerializer(serializers.ModelSerializer):
    designation_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = JobGrade
        fields = ["id", "name", "name_en", "description", "salary_min", "salary_max", "rank", "designation_count", "created_at"]
        read_only_fields = ["id", "rank", "created_at"]
        extra_kwargs = {"name": {"validators": []}}

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["name_base"], data["name"] = instance.name, instance.display_name
        return data

    def validate(self, attrs):
        low = attrs.get("salary_min", getattr(self.instance, "salary_min", None))
        high = attrs.get("salary_max", getattr(self.instance, "salary_max", None))
        if low is not None and high is not None and low > high:
            raise serializers.ValidationError({"salary_max": "The maximum salary must not be below the minimum."})
        return attrs

    def validate_name(self, value):
        value = value.strip()
        if JobGrade.objects.exclude(pk=getattr(self.instance, "pk", None)).filter(name__iexact=value).exists():
            raise serializers.ValidationError("A job level with this name already exists.")
        return value

    def create(self, validated_data):
        # a new level goes to the bottom of the list; HR moves it up from there
        last = JobGrade.objects.order_by("-rank").values_list("rank", flat=True).first() or 0
        validated_data["rank"] = last + 1
        return super().create(validated_data)


class DesignationSerializer(serializers.ModelSerializer):
    employee_count = serializers.IntegerField(read_only=True)
    grade_name = serializers.CharField(source="grade.display_name", read_only=True, default=None)
    grade_salary_min = serializers.DecimalField(source="grade.salary_min", max_digits=12, decimal_places=2, read_only=True, default=None)
    grade_salary_max = serializers.DecimalField(source="grade.salary_max", max_digits=12, decimal_places=2, read_only=True, default=None)

    class Meta:
        model = Designation
        fields = ["id", "title", "title_en", "grade", "grade_name", "grade_salary_min", "grade_salary_max",
                  "description", "responsibilities", "qualifications", "employee_count", "created_at"]
        read_only_fields = ["id", "created_at"]
        extra_kwargs = {"title": {"validators": []}}

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["title_base"], data["title"] = instance.title, instance.display_title
        return data

    def validate_title(self, value):
        value = value.strip()
        if Designation.objects.exclude(pk=getattr(self.instance, "pk", None)).filter(title__iexact=value).exists():
            raise serializers.ValidationError("A job title with this name already exists.")
        return value


class EmployeeListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""
    full_name = serializers.CharField(source="user.get_full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    department_name = serializers.CharField(source="department.display_name", read_only=True, default=None)
    designation_title = serializers.CharField(source="designation.display_title", read_only=True, default=None)
    open_investigations = serializers.SerializerMethodField()
    archived = serializers.SerializerMethodField()
    # the employee's sign-in to the mobile app (managed from the employees list)
    login_active = serializers.BooleanField(source="user.is_active", read_only=True)
    web_enabled = serializers.SerializerMethodField()
    app_enabled = serializers.BooleanField(source="user.app_enabled", read_only=True)
    last_login = serializers.DateTimeField(source="user.last_login", read_only=True)
    # the phone: BOUND (an approved phone) / WAITING (app on, no phone yet) / null (no app access)
    phone_state = serializers.SerializerMethodField()
    multi_device = serializers.BooleanField(source="user.multi_device", read_only=True)
    # unit code + permanent number (ITD-00042)
    employee_code = serializers.CharField(source="code", read_only=True)

    class Meta:
        model = Employee
        fields = [
            "id", "user", "employee_id", "employee_code", "full_name", "email", "role",
            "department", "department_name", "designation", "designation_title",
            "employment_status", "employment_type",
            "date_of_joining", "date_of_leaving", "phone_number", "profile_picture",
            "open_investigations", "archived", "login_active", "last_login", "web_enabled", "app_enabled",
            "phone_state", "multi_device",
        ]

    def get_phone_state(self, obj):
        if not obj.user.app_enabled:
            return None
        bound = getattr(obj, "_bound", None)
        if bound is None:
            bound = obj.user.devices.filter(status="APPROVED").exists()
        return "BOUND" if bound else "WAITING"

    def get_open_investigations(self, obj) -> int:
        return getattr(obj, "open_investigations", 0)

    def get_archived(self, obj) -> bool:
        return not obj.is_active

    def get_web_enabled(self, obj) -> bool:
        from apps.core.access import has_web_access

        return has_web_access(obj.user)


class EmployeeDetailSerializer(serializers.ModelSerializer):
    """Full detail serializer for retrieve/update."""
    full_name = serializers.CharField(source="user.get_full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    department_name = serializers.CharField(source="department.display_name", read_only=True, default=None)
    designation_title = serializers.CharField(source="designation.display_title", read_only=True, default=None)
    reports_to_name = serializers.CharField(
        source="reports_to.user.get_full_name", read_only=True, default=None
    )
    shift_name = serializers.CharField(source="shift.name", read_only=True, default=None)
    payroll_policy_name = serializers.CharField(source="payroll_policy.name", read_only=True, default=None)
    # the units this person heads (any unit, not only their own)
    headed_units = serializers.SerializerMethodField()
    # head of the unit they belong to: true makes them its head, false steps them down (unset: no change)
    make_head = serializers.BooleanField(write_only=True, required=False)
    employee_code = serializers.CharField(source="code", read_only=True)

    class Meta:
        model = Employee
        fields = [
            "id", "user", "employee_id", "employee_code", "full_name", "email", "role", "headed_units", "make_head",
            "department", "department_name",
            "designation", "designation_title",
            "reports_to", "reports_to_name",
            "shift", "shift_name", "work_locations", "remote_punch_allowed", "attendance_exempt",
            "phone_number", "emergency_contact",
            "date_of_birth", "gender", "national_id", "address",
            "profile_picture",
            "date_of_joining", "date_of_leaving",
            "employment_status", "employment_type",
            "biometric_id", "base_salary",
            "bank_name", "bank_account_number", "bank_branch",
            "social_insurance_number", "is_insured", "insurable_wage", "is_tax_exempt",
            "payroll_policy", "payroll_policy_name",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "user", "employee_id", "created_at", "updated_at"]
        # uniqueness is checked in validate() (case-insensitive, names the holder)
        extra_kwargs = {f: {"validators": []} for f in ("national_id", "biometric_id")}

    def get_headed_units(self, obj) -> list[dict]:
        return [{"id": str(u.id), "name": u.display_name, "kind": u.kind}
                for u in Department.objects.filter(head_id=obj.user_id).order_by("name")]

    def update(self, instance, validated_data):
        make_head = validated_data.pop("make_head", None)
        employee = super().update(instance, validated_data)
        if make_head is not None and employee.department_id:
            set_unit_head(employee, make_head)
        return employee

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request is not None and not can(request.user, "employees.sensitive.view") and instance.user_id != request.user.id:
            for field in SENSITIVE_FIELDS:
                data.pop(field, None)
        return data

    def validate_phone_number(self, value):
        return clean_phone(value)

    def validate(self, attrs):
        # once set, the job title changes only through a promotion / transfer / demotion (kept in the history)
        if self.instance is not None and self.instance.designation_id and "designation" in attrs \
                and attrs["designation"] is not None and attrs["designation"].pk != self.instance.designation_id:
            raise serializers.ValidationError({"designation": "Change the job title through a promotion, transfer or "
                                                              "demotion in Actions & penalties."})
        request = self.context.get("request")
        if request is not None and not can(request.user, "employees.sensitive.edit"):
            changed = [f for f in SENSITIVE_FIELDS if f in attrs and attrs[f] != getattr(self.instance, f, None)
                       and attrs[f] not in (None, "", 0, False)]
            if changed:
                raise serializers.ValidationError({f: "You are not allowed to set this field." for f in changed})
        from .uniqueness import find, message

        taken = {}
        for field in ("national_id", "biometric_id"):
            value = attrs.get(field)
            if value and value != getattr(self.instance, field, None):
                holder = find(field, value, self.instance)
                if holder:
                    taken[field] = message(field, holder)
        # the mobile number signs in too, so two employees can't share one
        phone = attrs.get("phone_number")
        if phone and phone != getattr(self.instance, "phone_number", None):
            holder = find("phone", phone, self.instance)
            if holder:
                taken["phone_number"] = message("phone", holder)
        if taken:
            raise serializers.ValidationError(taken)
        reports_to = attrs.get("reports_to")
        if reports_to is not None and self.instance is not None and reports_to.pk == self.instance.pk:
            raise serializers.ValidationError({"reports_to": "An employee cannot report to themself."})
        leaving = attrs.get("date_of_leaving", getattr(self.instance, "date_of_leaving", None))
        joining = attrs.get("date_of_joining", getattr(self.instance, "date_of_joining", None))
        if leaving and joining and leaving < joining:
            raise serializers.ValidationError({"date_of_leaving": "Must be after the joining date."})
        return attrs


class EmployeeCreateSerializer(EmployeeDetailSerializer):
    """
    Create the login account and the employee profile in one request.
    Pass either `user` (existing account id) or email/first_name/last_name/password.
    """

    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)
    user_email = serializers.EmailField(write_only=True, required=False, allow_blank=True)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)
    password = serializers.CharField(write_only=True, required=False, min_length=10)
    # adding the employee from an account request: the account keeps the password they chose
    signup_request = serializers.PrimaryKeyRelatedField(
        queryset=SignupRequest.objects.filter(status="PENDING"), write_only=True, required=False, allow_null=True)
    # like Active Directory: changed at the first sign-in (default), or kept as set
    must_change_password = serializers.BooleanField(write_only=True, required=False, default=True)
    user_role = serializers.ChoiceField(choices=User.Role.choices, write_only=True, required=False,
                                        default=User.Role.EMPLOYEE)
    # a custom permission role on that level (none = the level's default role)
    access_role = serializers.PrimaryKeyRelatedField(queryset=AccessRole.objects.all(), write_only=True,
                                                     required=False, allow_null=True)
    # where the new account signs in; unset = app yes, web for back-office levels / the HR department
    web_access = serializers.BooleanField(write_only=True, required=False)
    app_access = serializers.BooleanField(write_only=True, required=False, default=True)

    class Meta(EmployeeDetailSerializer.Meta):
        fields = EmployeeDetailSerializer.Meta.fields + [
            "user_email", "first_name", "last_name", "password", "user_role", "access_role", "web_access",
            "app_access", "must_change_password", "signup_request",
        ]
        read_only_fields = ["id", "employee_id", "created_at", "updated_at"]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        # a new hire always gets a job (only deleting a job leaves people without one)
        if not attrs.get("designation"):
            raise serializers.ValidationError({"designation": "Choose the job."})
        user = attrs.get("user")
        if user is not None:
            if Employee.objects.filter(user=user).exists():
                raise serializers.ValidationError({"user": "This user already has an employee profile."})
            return attrs
        # no e-mail is fine: the employee signs in with their code or mobile number
        needed = ("first_name", "last_name") if attrs.get("signup_request") else ("first_name", "last_name", "password")
        missing = [f for f in needed if not attrs.get(f)]
        if missing:
            raise serializers.ValidationError({f: "Required when not linking an existing user." for f in missing})
        from .uniqueness import find, message

        holder = find("email", attrs.get("user_email"))
        if holder:
            raise serializers.ValidationError({"user_email": message("email", holder)})
        role = attrs.get("user_role", User.Role.EMPLOYEE)
        request = self.context["request"]
        if role in (User.Role.SUPER_ADMIN, User.Role.HR_MANAGER) and request.user.role != User.Role.SUPER_ADMIN:
            raise serializers.ValidationError({"user_role": "Only a Super Admin can assign this role."})
        access_role = attrs.get("access_role")
        if access_role is not None and access_role.base_role != role:
            raise serializers.ValidationError({"access_role": "This permission role belongs to another access level."})
        if attrs.get("password"):
            validate_password(attrs["password"])
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        email = validated_data.pop("user_email", None)
        first = validated_data.pop("first_name", None)
        last = validated_data.pop("last_name", None)
        password = validated_data.pop("password", None)
        must_change = validated_data.pop("must_change_password", True)
        request_ = validated_data.pop("signup_request", None)
        role = validated_data.pop("user_role", User.Role.EMPLOYEE)
        access_role = validated_data.pop("access_role", None)
        web = validated_data.pop("web_access", None)
        app = validated_data.pop("app_access", True)
        make_head = validated_data.pop("make_head", False)
        if web is None:
            from apps.core.access import default_web_access

            web = default_web_access(role, validated_data.get("department"))
        if validated_data.get("user") is None:
            validated_data["user"] = User.objects.create_user(
                email=email, password=password, first_name=first, last_name=last,
                role=role, access_role=access_role, must_change_password=must_change, web_enabled=web, app_enabled=app,
            )
            if request_ is not None and not password:
                # the password they chose when asking for the account
                validated_data["user"].password = request_.password_hash
                validated_data["user"].must_change_password = False
                validated_data["user"].save(update_fields=["password", "must_change_password"])
            if app:
                # the code that binds their phone (shown to HR after saving)
                from apps.accounts.services import device_code

                self._device_code = device_code(validated_data["user"], self.context["request"].user).code
        # the permanent number: the next after the highest ever given (locked so two hires can't share it)
        Employee.objects.select_for_update().order_by("-employee_id").first()
        validated_data["employee_id"] = next_employee_number()
        employee = super().create(validated_data)
        if make_head and employee.department_id:
            set_unit_head(employee, True)
        if request_ is not None:
            from apps.accounts.signup import accept

            accept(request_, employee, self.context["request"].user)
        return employee


    def to_representation(self, instance):
        data = super().to_representation(instance)
        code = getattr(self, "_device_code", None)
        if code:
            # to hand to the employee with their password
            data["device_code"] = code
        return data


class SelfProfileUpdateSerializer(serializers.ModelSerializer):
    """Fields an employee may update about themself from the mobile app."""

    class Meta:
        model = Employee
        fields = ["phone_number", "emergency_contact", "address", "profile_picture"]

    def validate_phone_number(self, value):
        return clean_phone(value)


class EmployeeDocumentSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.user.get_full_name", read_only=True)
    doc_type_display = serializers.CharField(source="get_doc_type_display", read_only=True)
    days_to_expiry = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeDocument
        fields = [
            "id", "employee", "employee_name", "doc_type", "doc_type_display", "title", "file",
            "document_number", "issue_date", "expiry_date", "days_to_expiry", "notes",
            "visible_to_employee", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_days_to_expiry(self, obj) -> int | None:
        if not obj.expiry_date:
            return None
        from apps.core.utils import local_today

        return (obj.expiry_date - local_today()).days


class EmployeeActionSerializer(serializers.ModelSerializer):
    """Administrative / disciplinary action. Business rules: apps/employees/actions.py."""

    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    employee_code = serializers.CharField(source="employee.code", read_only=True)
    department_name = serializers.CharField(source="employee.department_name", read_only=True)
    employment_status = serializers.CharField(source="employee.employment_status", read_only=True)
    parent_reference = serializers.CharField(source="parent.reference", read_only=True, default=None)
    created_by_name = serializers.CharField(source="created_by.get_full_name", read_only=True, default=None)
    closed_by_name = serializers.CharField(source="closed_by.get_full_name", read_only=True, default=None)
    period_days = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()
    designation_title = serializers.CharField(source="employee.designation_title", read_only=True)
    new_designation_title = serializers.CharField(source="new_designation.display_title", read_only=True, default=None)
    new_department_name = serializers.CharField(source="new_department.display_name", read_only=True, default=None)
    previous_designation_title = serializers.CharField(source="previous_designation.display_title", read_only=True, default=None)
    previous_department_name = serializers.CharField(source="previous_department.display_name", read_only=True, default=None)
    # investigation: also suspend the employee pending the investigation
    suspend = serializers.DictField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = EmployeeAction
        fields = [
            "id", "reference", "employee", "employee_name", "employee_code", "department_name", "employment_status",
            "action_type", "status", "action_date", "subject", "details", "parent", "parent_reference", "children",
            "start_date", "end_date", "period_days", "pay_percent", "days", "amount", "payroll_month",
            "investigation_at", "investigator", "outcome", "outcome_notes",
            "termination_reason", "disable_login", "visible_to_employee",
            "designation_title", "new_designation", "new_designation_title", "new_department", "new_department_name",
            "new_salary", "previous_designation_title", "previous_department_name", "previous_salary",
            "created_by_name", "closed_by_name", "closed_at", "cancel_reason", "created_at", "suspend",
        ]
        read_only_fields = ["id", "reference", "status", "outcome", "outcome_notes", "closed_at", "cancel_reason",
                            "created_at", "previous_salary"]
        # fixed once created
        create_only = ("employee", "action_type", "parent")

    def get_period_days(self, obj) -> int | None:
        if obj.start_date and obj.end_date:
            return (obj.end_date - obj.start_date).days + 1
        return None

    def get_children(self, obj) -> list:
        return [
            {"id": str(c.id), "reference": c.reference, "action_type": c.action_type, "status": c.status}
            for c in obj.children.all()
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request is not None and not can(request.user, "employees.sensitive.view") and instance.employee.user_id != request.user.id:
            data["amount"] = None
            data["new_salary"] = data["previous_salary"] = None
        return data

    def validate(self, attrs):
        from . import actions

        if self.instance is not None:
            for field in self.Meta.create_only:
                attrs.pop(field, None)
            attrs.pop("suspend", None)
            merged = {f: getattr(self.instance, f) for f in (
                "employee", "action_type", "parent", "action_date", "start_date", "end_date", "pay_percent", "days",
                "amount", "payroll_month", "termination_reason", "subject", "new_designation", "new_department",
                "new_salary",
            )}
            merged.update(attrs)
        else:
            merged = dict(attrs)
            if merged.get("action_type") in actions.PAYROLL_TYPES and not merged.get("payroll_month"):
                merged["payroll_month"] = actions.month_start(merged["action_date"])
            if merged.get("payroll_month"):
                merged["payroll_month"] = actions.month_start(merged["payroll_month"])
        errors = actions.validate(merged, self.instance)
        request = self.context.get("request")
        if attrs.get("new_salary") is not None and request is not None and not can(request.user, "employees.sensitive.edit"):
            errors["new_salary"] = "You are not allowed to set salaries."

        suspend = attrs.get("suspend")
        if suspend:
            if merged.get("action_type") != actions.Type.INVESTIGATION:
                errors["suspend"] = "Only with a referral to investigation."
            else:
                period = SuspendSerializer(data=suspend)
                if not period.is_valid():
                    errors["suspend"] = period.errors
                else:
                    attrs["suspend"] = period.validated_data
                    sub = actions.validate({
                        "employee": merged.get("employee"), "action_type": actions.Type.PRECAUTIONARY_SUSPENSION,
                        **period.validated_data,
                    })
                    if sub:
                        errors["suspend"] = " ".join(str(v) for v in sub.values())
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class SuspendSerializer(serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()


class CloseInvestigationSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=EmployeeAction.Outcome.choices)
    outcome_notes = serializers.CharField(required=False, allow_blank=True, default="")
    # PENALIZED: the penalty to impose (same fields as a new action, employee implied)
    penalty = serializers.DictField(required=False, allow_null=True)


class LiftSuspensionSerializer(serializers.Serializer):
    return_date = serializers.DateField(required=False)


class CancelActionSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")
