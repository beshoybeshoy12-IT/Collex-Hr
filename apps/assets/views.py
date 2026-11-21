"""Views for custody (العهد): categories, custody items, handovers, returns and settlements."""
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.db.models import Count, Prefetch, ProtectedError
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from rest_framework.exceptions import PermissionDenied

from apps.core.permissions import can_any, no_user, require, require_actions
from apps.notifications.services import Category, notify

from apps.core.documents import file_response, lang_of

from . import documents, receipts
from .models import Asset, AssetAssignment, AssetAttachment, AssetCategory, AssetStore
from .serializers import (
    AssetAssignmentSerializer,
    AssetCategorySerializer,
    AssetSerializer,
    AssetStoreSerializer,
    CashIssueSerializer,
    StockSerializer,
    ReturnSerializer,
    SettleSerializer,
)


# Who may see which custody: items (store, with employees, movements) and cash separately
ITEM_READ = ("assets.items.view", "assets.custody.view", "assets.movements.view")
CASH_READ = ("assets.cash.view",)
ANY_READ = ITEM_READ + CASH_READ + ("assets.categories.manage", "assets.stores.manage")


def visible_kinds(user) -> list:
    kinds = []
    if can_any(user, *ITEM_READ):
        kinds.append(AssetCategory.Kind.ITEM)
    if can_any(user, *CASH_READ):
        kinds.append(AssetCategory.Kind.CASH)
    return kinds


def check_kind(user, kind, item_perm, cash_perm):
    """An action on an item needs `item_perm`, on cash `cash_perm`."""
    if not can_any(user, item_perm if kind == AssetCategory.Kind.ITEM else cash_perm):
        raise PermissionDenied()


@extend_schema(tags=["Assets"])
class AssetCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = AssetCategorySerializer
    permission_classes = [require("assets.categories.manage", read=ANY_READ)]
    search_fields = ["name", "code_prefix"]

    def get_queryset(self):
        return AssetCategory.objects.annotate(asset_count=Count("assets")).order_by("name")

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise serializers.ValidationError("This category has custody items; delete or move them first.")


@extend_schema(tags=["Assets"])
class AssetStoreViewSet(viewsets.ModelViewSet):
    """The company's stores; an item not with an employee sits in one."""

    serializer_class = AssetStoreSerializer
    permission_classes = [require("assets.stores.manage", read=ANY_READ)]
    search_fields = ["name", "location"]

    def get_queryset(self):
        from django.db.models import Q

        here = Q(assets__category__kind=AssetCategory.Kind.ITEM) & ~Q(assets__status=Asset.Status.ASSIGNED)
        return AssetStore.objects.annotate(item_count=Count("assets", filter=here)).order_by("name")

    def perform_destroy(self, instance):
        if instance.assets.exists():
            raise serializers.ValidationError("This store has items; move them to another store first.")
        instance.delete()


@extend_schema(tags=["Assets"])
class AssetViewSet(viewsets.ModelViewSet):
    """
    Custody. `?where=store` the items in the company's stores (not with anyone),
    `?where=employees` the items with employees.
    """

    serializer_class = AssetSerializer
    permission_classes = [require_actions(
        read=ANY_READ, create="assets.items.create", edit="assets.items.edit", delete="assets.items.delete",
        stock="assets.items.edit", issue_cash="assets.cash.issue", summary=ANY_READ,
    )]
    filterset_fields = ["category", "category__kind", "status", "condition", "store"]
    search_fields = ["name", "asset_tag", "serial_number", "assignments__employee__employee_id",
                     "assignments__employee__user__first_name", "assignments__employee__user__last_name"]

    def get_queryset(self):
        handovers = AssetAssignment.objects.select_related(
            "asset__category", "employee__user", "assigned_by", "closed_by", "shortage_loan"
        ).prefetch_related("attachments")
        qs = (
            Asset.objects.select_related("category", "store")
            .prefetch_related(Prefetch("assignments", queryset=handovers))
            .order_by("-created_at")
            .distinct()
        )
        if no_user(self):
            return qs.none()
        qs = qs.filter(category__kind__in=visible_kinds(self.request.user))
        where = self.request.query_params.get("where")
        if where == "store":
            qs = qs.filter(category__kind=AssetCategory.Kind.ITEM).exclude(status=Asset.Status.ASSIGNED)
        elif where == "employees":
            qs = qs.filter(category__kind=AssetCategory.Kind.ITEM, status=Asset.Status.ASSIGNED)
        return qs

    @extend_schema(request=StockSerializer, responses=AssetSerializer)
    @action(detail=True, methods=["post"])
    def stock(self, request, pk=None):
        """An item in the stores: move it to another store, or set it available / in maintenance / retired."""
        asset = self.get_object()
        if asset.category.kind != AssetCategory.Kind.ITEM or asset.status == Asset.Status.ASSIGNED:
            raise serializers.ValidationError("Only an item that is in the stores can be moved.")
        s = StockSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        for field, value in s.validated_data.items():
            setattr(asset, field, value)
        asset.save()
        return Response(AssetSerializer(self.get_queryset().get(pk=asset.pk)).data)

    def perform_update(self, serializer):
        if AssetSerializer().get_locked(serializer.instance):
            raise serializers.ValidationError("This custody is closed and kept as a record; it can't be edited.")
        serializer.save()

    def perform_create(self, serializer):
        if serializer.validated_data["category"].kind == AssetCategory.Kind.CASH:
            raise serializers.ValidationError("Cash custody is issued to an employee (issue-cash), not stocked.")
        serializer.save()

    @extend_schema(request=CashIssueSerializer, responses=AssetSerializer)
    @action(detail=False, methods=["post"], url_path="issue-cash")
    @transaction.atomic
    def issue_cash(self, request):
        """Hand cash to an employee: creates the cash custody (its own code) and its one handover."""
        s = CashIssueSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        asset_s = AssetSerializer(data={"category": d["category"].pk, "name": d["name"], "specs": d["specs"],
                                        "description": d["description"], "purchase_cost": d["amount"]})
        asset_s.is_valid(raise_exception=True)
        asset = asset_s.save()
        handover = AssetAssignmentSerializer(data={"asset": asset.pk, "employee": d["employee"].pk,
                                                    "assigned_date": d["assigned_date"], "amount": d["amount"],
                                                    "notes": d["notes"]})
        handover.is_valid(raise_exception=True)
        AssetAssignmentViewSet(request=request, format_kwarg=None).perform_create(handover)
        return Response(AssetSerializer(self.get_queryset().get(pk=asset.pk)).data, status=201)

    def perform_destroy(self, instance):
        if AssetAssignment.objects.filter(asset=instance).exists():  # not the prefetched (current-only) set
            raise serializers.ValidationError("This custody has a handover history; retire it instead of deleting.")
        instance.delete()

    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Header figures for the item register and the cash advances."""
        from django.db.models import Sum

        items = Asset.objects.filter(category__kind=AssetCategory.Kind.ITEM)
        in_stores = items.exclude(status=Asset.Status.ASSIGNED)
        open_cash = AssetAssignment.objects.filter(is_current=True, asset__category__kind=AssetCategory.Kind.CASH)
        settled = AssetAssignment.objects.filter(state=AssetAssignment.State.SETTLED)
        shortages = [a.balance for a in settled if a.balance and a.balance > 0]
        return Response({
            "items": items.count(),
            "items_assigned": items.filter(status=Asset.Status.ASSIGNED).count(),
            "items_available": items.filter(status=Asset.Status.AVAILABLE).count(),
            "items_out_of_service": items.filter(status__in=[Asset.Status.IN_MAINTENANCE, Asset.Status.RETIRED]).count(),
            "items_in_stores": in_stores.count(),
            # how many in each status, so the filters offer only what exists
            "item_statuses": dict(in_stores.values_list("status").annotate(n=Count("id")).order_by()),
            "cash_statuses": dict(Asset.objects.filter(category__kind=AssetCategory.Kind.CASH)
                                  .values_list("status").annotate(n=Count("id")).order_by()),
            "stores": AssetStore.objects.filter(is_active=True).count(),
            "cash_open": open_cash.count(),
            "cash_out": open_cash.aggregate(s=Sum("amount"))["s"] or 0,
            "cash_settled": settled.count(),
            "shortages": sum(shortages) if shortages else 0,
        })


@extend_schema(tags=["Assets"])
class AssetAssignmentViewSet(viewsets.ModelViewSet):
    """Handovers. Create = hand over; `return` (items) and `settle` (cash) close them."""

    serializer_class = AssetAssignmentSerializer
    permission_classes = [require_actions(
        read=ANY_READ, create=("assets.custody.handover", "assets.cash.issue"), return_asset="assets.custody.return",
        settle="assets.cash.settle", file=ANY_READ, acknowledgment=ANY_READ,
        signed_acknowledgment=("assets.custody.handover", "assets.cash.issue"),
    )]
    filterset_fields = ["employee", "asset", "is_current", "state", "asset__category__kind", "asset__category"]
    search_fields = ["asset__asset_tag", "asset__name", "employee__employee_id",
                     "employee__user__first_name", "employee__user__last_name"]
    ordering_fields = ["assigned_date", "returned_date"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        qs = AssetAssignment.objects.select_related(
            "asset__category", "employee__user", "assigned_by", "closed_by", "shortage_loan", "return_store"
        ).prefetch_related("attachments")
        if no_user(self):
            return qs.none()
        return qs.filter(asset__category__kind__in=visible_kinds(self.request.user))

    @transaction.atomic
    def perform_create(self, serializer):
        asset = Asset.objects.select_for_update().get(pk=serializer.validated_data["asset"].pk)
        check_kind(self.request.user, asset.category.kind, "assets.custody.handover", "assets.cash.issue")
        if asset.status != Asset.Status.AVAILABLE:
            raise serializers.ValidationError({"asset": f"This custody is not available ({asset.get_status_display()})."})
        if asset.category.kind == AssetCategory.Kind.CASH and asset.assignments.exists():
            raise serializers.ValidationError({"asset": "Cash custody is issued once; issue a new cash custody instead."})
        assignment = serializer.save(assigned_by=self.request.user, is_current=True, state=AssetAssignment.State.ACTIVE)
        asset.status = Asset.Status.ASSIGNED
        asset.store = None  # it leaves the store; on return HR chooses the store it goes into
        asset.save(update_fields=["status", "store", "updated_at"])
        what = f"{assignment.amount} EGP" if assignment.amount is not None else f"{asset.name} ({asset.asset_tag})"
        notify(
            assignment.employee.user,
            "Custody handed to you",
            f"{what} was handed to you on {assignment.assigned_date}.",
            category=Category.ASSET,
            data={"type": "asset", "id": assignment.id},
        )

    def _open(self, kind):
        assignment = self.get_object()
        if not assignment.is_current:
            raise serializers.ValidationError("This handover is already closed.")
        if assignment.asset.category.kind != kind:
            raise serializers.ValidationError(
                "Cash custody is settled, not returned." if kind == "ITEM" else "Only cash custody is settled."
            )
        return assignment

    @staticmethod
    def _check_date(assignment, day):
        if day < assignment.assigned_date:
            raise serializers.ValidationError("The date can't be before the handover date.")

    @extend_schema(request=ReturnSerializer, responses=AssetAssignmentSerializer)
    @action(detail=True, methods=["post"], url_path="return")
    @transaction.atomic
    def return_asset(self, request, pk=None):
        """An item comes back into a store: date, its condition now, which store, notes."""
        assignment = self._open("ITEM")
        s = ReturnSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        self._check_date(assignment, d["returned_date"])
        asset = assignment.asset
        condition = d.get("condition") or asset.condition
        assignment.state = AssetAssignment.State.RETURNED
        assignment.is_current = False
        assignment.returned_date = d["returned_date"]
        assignment.return_condition = condition
        store = d.get("store")
        if store is None:
            active = list(AssetStore.objects.filter(is_active=True)[:2])
            if not active:
                raise serializers.ValidationError({"store": "Add a store first: the item goes back into one."})
            if len(active) > 1:
                raise serializers.ValidationError({"store": "Choose the store the item goes back into."})
            store = active[0]
        assignment.return_store = store
        assignment.close_notes = d["notes"]
        assignment.closed_by = request.user
        assignment.save()
        asset.condition = condition
        asset.store = store
        asset.status = Asset.Status.RETIRED if condition == Asset.Condition.DISPOSED else Asset.Status.AVAILABLE
        asset.save(update_fields=["status", "condition", "store", "updated_at"])
        return Response(AssetAssignmentSerializer(assignment).data)

    @extend_schema(request=SettleSerializer, responses=AssetAssignmentSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def settle(self, request, pk=None):
        """
        Cash is closed: what was spent (receipts attached) and what was handed back, on a date.
        A shortage is closed by a salary deduction (a payroll schedule like an advance),
        a task-completion reward, the accounts department, or another written reason.
        """
        assignment = self._open("CASH")
        s = SettleSerializer(data=request.data, context={"amount": assignment.amount})
        s.is_valid(raise_exception=True)
        d = s.validated_data
        self._check_date(assignment, d["settled_date"])
        files = request.FILES.getlist("files")
        receipts.validate(files)
        assignment.state = AssetAssignment.State.SETTLED
        assignment.is_current = False
        assignment.returned_date = d["settled_date"]
        assignment.spent_amount = d["spent_amount"]
        assignment.returned_amount = d["returned_amount"]
        assignment.close_notes = d["notes"]
        assignment.shortage_resolution = d["shortage_resolution"]
        assignment.shortage_reason = d["shortage_reason"].strip()
        assignment.closed_by = request.user
        if d["shortage_resolution"] == AssetAssignment.Resolution.SALARY_DEDUCTION:
            from apps.payroll.services import create_loan

            assignment.shortage_loan = create_loan(
                assignment.employee, d["shortage"], d["deduction_installments"],
                notes=f"Custody shortage {assignment.asset.asset_tag} ({assignment.returned_date})",
            )
        assignment.save()
        receipts.store(assignment, files)
        asset = assignment.asset
        asset.status = Asset.Status.SETTLED  # closed for good: kept as the record of this advance
        asset.save(update_fields=["status", "updated_at"])
        balance = assignment.balance
        if balance and assignment.shortage_resolution in ("", AssetAssignment.Resolution.SALARY_DEDUCTION):
            notify(
                assignment.employee.user,
                "Cash custody settled",
                f"{assignment.amount} EGP settled on {assignment.returned_date}: "
                + (f"{balance} EGP shortage, deducted from your salary over {assignment.shortage_loan.installments_count} month(s)."
                   if balance > 0 else f"{-balance} EGP due to you."),
                category=Category.ASSET,
                data={"type": "asset", "id": assignment.id},
            )
        return Response(AssetAssignmentSerializer(self.get_queryset().get(pk=assignment.pk)).data)  # with the new receipts

    @action(detail=True, methods=["get"], url_path=r"files/(?P<file_id>[0-9a-f-]+)")
    def file(self, request, pk=None, file_id=None):
        """A receipt kept with this handover (custody staff only)."""
        attachment = get_object_or_404(self.get_object().attachments, pk=file_id)
        return FileResponse(attachment.file.open("rb"), filename=attachment.name, content_type=attachment.content_type)

    @extend_schema(parameters=[OpenApiParameter("lang", str)], responses={(200, "application/pdf"): bytes})
    @action(detail=True, methods=["get"])
    def acknowledgment(self, request, pk=None):
        """The custody receipt acknowledgment for the employee to sign (PDF)."""
        a = self.get_object()
        return file_response(documents.acknowledgment(a, lang_of(request)),
                             f"{a.asset.asset_tag}_{a.employee.code}_acknowledgment", "pdf")

    @action(detail=True, methods=["post"], url_path="signed-acknowledgment")
    @transaction.atomic
    def signed_acknowledgment(self, request, pk=None):
        """Keep the acknowledgment signed by the employee (one image or PDF; a new upload replaces it)."""
        assignment = self.get_object()
        check_kind(request.user, assignment.asset.category.kind, "assets.custody.handover", "assets.cash.issue")
        files = request.FILES.getlist("file")
        if len(files) != 1:
            raise serializers.ValidationError({"file": "Attach the signed acknowledgment (one image or PDF)."})
        receipts.validate(files)
        for old in assignment.attachments.filter(kind=AssetAttachment.Kind.SIGNED_ACK):
            old.file.delete(save=False)
            old.delete()
        receipts.store(assignment, files, kind=AssetAttachment.Kind.SIGNED_ACK)
        return Response(AssetAssignmentSerializer(self.get_queryset().get(pk=assignment.pk)).data)
