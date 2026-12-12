import { Search, Users } from "lucide-react";
import { useState } from "react";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { formatDate } from "@/lib/format";
import { adminService } from "@/services";
import { errorMessage } from "@/services/http";
import type { CompanyUserRow } from "@/types/admin";

export default function UserManagementPage() {
  const { toast } = useToast();
  const users = useAsync(() => adminService.listCompanyUsers());
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<"" | "active" | "inactive">("");
  const [pending, setPending] = useState<CompanyUserRow | null>(null);
  const [busy, setBusy] = useState(false);

  const rows = (users.data ?? []).filter((u) => {
    const text = `${u.email} ${u.companyName}`.toLowerCase();
    if (q.trim() && !text.includes(q.trim().toLowerCase())) return false;
    if (status === "active" && !u.isActive) return false;
    if (status === "inactive" && u.isActive) return false;
    return true;
  });

  const apply = async (u: CompanyUserRow, isActive: boolean) => {
    setBusy(true);
    try {
      const updated = await adminService.setUserActive(u.userId, isActive);
      users.setData((prev) => (prev ?? []).map((x) => (x.userId === u.userId ? updated : x)));
      toast({ tone: "success", title: isActive ? "User activated" : "User deactivated", description: u.email });
      setPending(null);
    } catch (err) {
      toast({ tone: "error", title: "Could not change user status", description: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Company User Management" description="View company accounts and activate or deactivate them. Deactivated users cannot sign in." />

      <Card className="mb-4 p-4">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-sage-500" aria-hidden />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search email or company" className="pl-9" aria-label="Search users" />
          </div>
          <Select value={status} onChange={(e) => setStatus(e.target.value as typeof status)} aria-label="Filter by status" className="sm:w-44">
            <option value="">All users</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
          </Select>
        </div>
      </Card>

      <Card className="overflow-hidden">
        {users.error ? (
          <div className="p-5">
            <ErrorState message={users.error} onRetry={users.reload} />
          </div>
        ) : users.loading ? (
          <LoadingRows rows={5} className="p-5" />
        ) : rows.length === 0 ? (
          <div className="p-5">
            <EmptyState icon={Users} title="No users found" description="Try a different search or filter." />
          </div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>User</TableHead>
                <TableHead>Company</TableHead>
                <TableHead>Profile</TableHead>
                <TableHead>Registered</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Active</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((u) => (
                <TableRow key={u.userId}>
                  <TableCell className="font-medium">{u.email}</TableCell>
                  <TableCell className="max-w-64 truncate">{u.companyName}</TableCell>
                  <TableCell>
                    <Badge variant={u.profileStatus === "complete" ? "success" : "warning"}>{u.profileStatus === "complete" ? "Complete" : "Incomplete"}</Badge>
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground">{formatDate(u.createdAt)}</TableCell>
                  <TableCell>
                    <Badge variant={u.isActive ? "success" : "neutral"}>{u.isActive ? "Active" : "Inactive"}</Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <Switch
                      checked={u.isActive}
                      label={`${u.isActive ? "Deactivate" : "Activate"} ${u.email}`}
                      onCheckedChange={(next) => (next ? apply(u, true) : setPending(u))}
                      disabled={busy}
                    />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Card>
      <DemoNotice className="mt-4">Accounts listed here are demo accounts stored in this browser.</DemoNotice>

      <ConfirmDialog
        open={pending !== null}
        title="Deactivate this user?"
        description={`${pending?.email ?? ""} will be signed out and cannot sign in until reactivated. Their company data is kept.`}
        confirmLabel="Deactivate"
        destructive
        loading={busy}
        onConfirm={() => pending && apply(pending, false)}
        onClose={() => setPending(null)}
      />
    </>
  );
}
