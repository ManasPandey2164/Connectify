import { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useRecoilValue } from "recoil";
import { user } from "../../recoil/atom";
import api from "../../lib/api";
import {
  IconUsers,
  IconUserCheck,
  IconNetwork,
  IconClock,
  IconMessage,
  IconShieldLock,
  IconArrowLeft,
  IconSearch,
  IconRefresh,
  IconServer,
} from "@tabler/icons-react";
import {
  Button,
  Input,
  Chip,
  Modal,
  ModalContent,
  ModalHeader,
  ModalBody,
  ModalFooter,
  useDisclosure,
  Card,
  CardBody,
  Tabs,
  Tab,
} from "@nextui-org/react";
import { useToast } from "@chakra-ui/react";
import logo from "../../assets/logo.png";

interface AdminStats {
  total_users: number;
  active_users: number;
  total_connections: number;
  pending_requests: number;
  total_messages: number;
  recent_users: Array<{
    id: string;
    name: string;
    email: string;
    role: string;
    is_active: boolean;
    created_at: string;
  }>;
}

interface UserListItem {
  id: string;
  name: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

interface UserDetail {
  user: UserListItem;
  connections_count: number;
  messages_count: number;
  conversations_count: number;
}

interface AuditLogItem {
  id: string;
  admin_id?: string;
  admin_name?: string;
  admin_email?: string;
  action: string;
  target_user_id?: string;
  target_user_name?: string;
  target_user_email?: string;
  details?: string;
  created_at: string;
}

interface OverviewData {
  status: string;
  environment: string;
  database_url_scheme: string;
  active_connections_ws: number;
  total_users: number;
  active_users?: number;
  total_conversations: number;
  total_messages: number;
  uptime_status: string;
  uptime_seconds?: number;
  database_driver?: string;
  database_connected?: boolean;
}

export default function AdminPortal() {
  const navigate = useNavigate();
  const currentUser = useRecoilValue(user);
  const toast = useToast();

  const [selectedTab, setSelectedTab] = useState<string>("dashboard");

  // Stats state
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [loadingStats, setLoadingStats] = useState(false);

  // Users state
  const [users, setUsers] = useState<UserListItem[]>([]);
  const [totalUsers, setTotalUsers] = useState(0);
  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [loadingUsers, setLoadingUsers] = useState(false);

  // User details modal state
  const [selectedUserDetail, setSelectedUserDetail] = useState<UserDetail | null>(null);
  const {
    isOpen: isDetailOpen,
    onOpen: onDetailOpen,
    onOpenChange: onDetailOpenChange,
  } = useDisclosure();

  // Audit activity state
  const [activityLogs, setActivityLogs] = useState<AuditLogItem[]>([]);
  const [loadingLogs, setLoadingLogs] = useState(false);

  // System overview state
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [loadingOverview, setLoadingOverview] = useState(false);

  // Check role authorization
  const isAdmin = currentUser.role === "ADMIN";

  // Fetch Dashboard Stats
  const fetchStats = useCallback(async () => {
    setLoadingStats(true);
    try {
      const res = await api.get("/api/v1/admin/stats");
      if (res.data) setStats(res.data);
    } catch (err: any) {
      toast({
        title: "Failed to load admin stats",
        description: err.customMessage || "An error occurred",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    } finally {
      setLoadingStats(false);
    }
  }, [toast]);

  // Fetch Users
  const fetchUsers = useCallback(async () => {
    setLoadingUsers(true);
    try {
      const params: any = { limit: 50, offset: 0 };
      if (searchQuery.trim()) params.search = searchQuery.trim();
      if (roleFilter) params.role = roleFilter;
      if (statusFilter !== "") params.is_active = statusFilter === "true";

      const res = await api.get("/api/v1/admin/users", { params });
      if (res.data) {
        setUsers(res.data.users);
        setTotalUsers(res.data.total);
      }
    } catch (err: any) {
      toast({
        title: "Failed to load users",
        description: err.customMessage || "An error occurred",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    } finally {
      setLoadingUsers(false);
    }
  }, [searchQuery, roleFilter, statusFilter, toast]);

  // Fetch Activity Logs
  const fetchActivityLogs = useCallback(async () => {
    setLoadingLogs(true);
    try {
      const res = await api.get("/api/v1/admin/activity?limit=50");
      if (res.data) setActivityLogs(res.data.logs);
    } catch (err: any) {
      toast({
        title: "Failed to load audit logs",
        description: err.customMessage || "An error occurred",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    } finally {
      setLoadingLogs(false);
    }
  }, [toast]);

  // Fetch System Overview
  const fetchOverview = useCallback(async () => {
    setLoadingOverview(true);
    try {
      const res = await api.get("/api/v1/admin/overview");
      if (res.data) setOverview(res.data);
    } catch (err: any) {
      toast({
        title: "Failed to load system overview",
        description: err.customMessage || "An error occurred",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    } finally {
      setLoadingOverview(false);
    }
  }, [toast]);

  // Initial load
  useEffect(() => {
    if (isAdmin) {
      fetchStats();
      fetchUsers();
    }
  }, [isAdmin, fetchStats, fetchUsers]);

  // Tab switch effect
  useEffect(() => {
    if (!isAdmin) return;
    if (selectedTab === "dashboard") fetchStats();
    if (selectedTab === "users") fetchUsers();
    if (selectedTab === "activity") fetchActivityLogs();
    if (selectedTab === "overview") fetchOverview();
  }, [selectedTab, isAdmin, fetchStats, fetchUsers, fetchActivityLogs, fetchOverview]);

  // View user details
  const handleViewUserDetail = async (userId: string) => {
    try {
      const res = await api.get(`/api/v1/admin/users/${userId}`);
      if (res.data) {
        setSelectedUserDetail(res.data);
        onDetailOpen();
      }
    } catch (err: any) {
      toast({
        title: "Error fetching user details",
        description: err.customMessage || "Could not load user details",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    }
  };

  // Toggle User Active Status
  const handleToggleStatus = async (userItem: UserListItem) => {
    const newStatus = !userItem.is_active;
    const actionLabel = newStatus ? "activate" : "deactivate";

    try {
      await api.patch(`/api/v1/admin/users/${userItem.id}/status`, {
        is_active: newStatus,
      });
      toast({
        title: `User ${newStatus ? "Activated" : "Deactivated"}`,
        description: `${userItem.name} has been ${newStatus ? "reactivated" : "deactivated"}.`,
        status: "success",
        duration: 3000,
        isClosable: true,
      });
      fetchUsers();
      if (selectedTab === "dashboard") fetchStats();
    } catch (err: any) {
      toast({
        title: `Failed to ${actionLabel} user`,
        description: err.customMessage || "An error occurred",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    }
  };

  // Toggle User Role
  const handleToggleRole = async (userItem: UserListItem) => {
    const newRole = userItem.role === "ADMIN" ? "USER" : "ADMIN";
    try {
      await api.patch(`/api/v1/admin/users/${userItem.id}/role`, {
        role: newRole,
      });
      toast({
        title: "Role Updated",
        description: `${userItem.name} is now ${newRole}.`,
        status: "success",
        duration: 3000,
        isClosable: true,
      });
      fetchUsers();
    } catch (err: any) {
      toast({
        title: "Failed to update role",
        description: err.customMessage || "An error occurred",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    }
  };

  // Unauthorized screen for non-admin users
  if (!isAdmin) {
    return (
      <div className="h-screen w-screen flex flex-col items-center justify-center bg-gray-50 dark:bg-neutral-900 p-6">
        <div className="max-w-md w-full bg-white dark:bg-neutral-800 rounded-2xl shadow-xl p-8 border border-neutral-200 dark:border-neutral-700 text-center">
          <div className="w-16 h-16 rounded-full bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 flex items-center justify-center mx-auto mb-4">
            <IconShieldLock className="w-8 h-8" />
          </div>
          <h1 className="text-2xl font-bold text-neutral-900 dark:text-neutral-100">
            Access Restricted
          </h1>
          <p className="text-sm text-neutral-500 dark:text-neutral-400 mt-2">
            You do not have administrative privileges to access this portal. All administrative endpoints are guarded by server-side authorization.
          </p>
          <Button
            color="primary"
            className="mt-6 w-full bg-cyan-600 hover:bg-cyan-700 text-white font-medium shadow-md"
            startContent={<IconArrowLeft className="w-4 h-4" />}
            onPress={() => navigate("/dashboard")}
          >
            Return to Dashboard
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen w-screen flex flex-col bg-slate-50 dark:bg-neutral-900 overflow-hidden font-sans">
      {/* Top Header Bar */}
      <header className="h-16 px-6 bg-white dark:bg-neutral-800 border-b border-neutral-200 dark:border-neutral-700 flex items-center justify-between shadow-xs z-20">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <img src={logo} alt="Connectify" className="w-7 h-7" />
            <span className="text-xl font-bold text-neutral-900 dark:text-neutral-100">Connectify</span>
          </div>
          <span className="h-5 w-px bg-neutral-300 dark:bg-neutral-600"></span>
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-red-500/10 text-red-600 dark:text-red-400 text-xs font-bold uppercase tracking-wider">
            <IconShieldLock className="w-3.5 h-3.5" />
            Admin Portal
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right hidden sm:block">
            <p className="text-sm font-semibold text-neutral-800 dark:text-neutral-200">{currentUser.name}</p>
            <p className="text-xs text-neutral-400">{currentUser.email}</p>
          </div>
          <Button
            size="sm"
            variant="flat"
            color="default"
            className="font-medium bg-neutral-100 dark:bg-neutral-700 text-neutral-700 dark:text-neutral-200"
            startContent={<IconArrowLeft className="w-4 h-4" />}
            onPress={() => navigate("/dashboard")}
          >
            Back to App
          </Button>
        </div>
      </header>

      {/* Main Container with Tabs */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Navigation Tabs */}
        <div className="px-6 pt-4 bg-white dark:bg-neutral-800 border-b border-neutral-200 dark:border-neutral-700">
          <Tabs
            selectedKey={selectedTab}
            onSelectionChange={(key) => setSelectedTab(key as string)}
            variant="underlined"
            color="primary"
            classNames={{
              tabList: "gap-6",
              cursor: "w-full bg-cyan-600",
              tab: "max-w-fit px-1 h-10 font-semibold text-neutral-600 dark:text-neutral-300",
            }}
          >
            <Tab key="dashboard" title="Dashboard" />
            <Tab key="users" title="User Management" />
            <Tab key="activity" title="Activity History" />
            <Tab key="overview" title="System Overview" />
          </Tabs>
        </div>

        {/* Tab Content Area */}
        <div className="flex-1 overflow-y-auto p-6">
          {/* TAB 1: DASHBOARD */}
          {selectedTab === "dashboard" && (
            <div className="max-w-7xl mx-auto space-y-6">
              {/* Metric Cards Grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
                <Card className="border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-800 shadow-sm">
                  <CardBody className="p-4 flex flex-row items-center gap-4">
                    <div className="w-12 h-12 rounded-xl bg-cyan-500/10 text-cyan-600 flex items-center justify-center">
                      <IconUsers className="w-6 h-6" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-neutral-400 uppercase tracking-wider">Total Users</p>
                      <h3 className="text-2xl font-bold text-neutral-900 dark:text-neutral-100">
                        {stats ? stats.total_users : "—"}
                      </h3>
                    </div>
                  </CardBody>
                </Card>

                <Card className="border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-800 shadow-sm">
                  <CardBody className="p-4 flex flex-row items-center gap-4">
                    <div className="w-12 h-12 rounded-xl bg-green-500/10 text-green-600 flex items-center justify-center">
                      <IconUserCheck className="w-6 h-6" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-neutral-400 uppercase tracking-wider">Active Users</p>
                      <h3 className="text-2xl font-bold text-neutral-900 dark:text-neutral-100">
                        {stats ? stats.active_users : "—"}
                      </h3>
                    </div>
                  </CardBody>
                </Card>

                <Card className="border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-800 shadow-sm">
                  <CardBody className="p-4 flex flex-row items-center gap-4">
                    <div className="w-12 h-12 rounded-xl bg-indigo-500/10 text-indigo-600 flex items-center justify-center">
                      <IconNetwork className="w-6 h-6" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-neutral-400 uppercase tracking-wider">Connections</p>
                      <h3 className="text-2xl font-bold text-neutral-900 dark:text-neutral-100">
                        {stats ? stats.total_connections : "—"}
                      </h3>
                    </div>
                  </CardBody>
                </Card>

                <Card className="border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-800 shadow-sm">
                  <CardBody className="p-4 flex flex-row items-center gap-4">
                    <div className="w-12 h-12 rounded-xl bg-amber-500/10 text-amber-600 flex items-center justify-center">
                      <IconClock className="w-6 h-6" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-neutral-400 uppercase tracking-wider">Pending Requests</p>
                      <h3 className="text-2xl font-bold text-neutral-900 dark:text-neutral-100">
                        {stats ? stats.pending_requests : "—"}
                      </h3>
                    </div>
                  </CardBody>
                </Card>

                <Card className="border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-800 shadow-sm">
                  <CardBody className="p-4 flex flex-row items-center gap-4">
                    <div className="w-12 h-12 rounded-xl bg-purple-500/10 text-purple-600 flex items-center justify-center">
                      <IconMessage className="w-6 h-6" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-neutral-400 uppercase tracking-wider">Total Messages</p>
                      <h3 className="text-2xl font-bold text-neutral-900 dark:text-neutral-100">
                        {stats ? stats.total_messages : "—"}
                      </h3>
                    </div>
                  </CardBody>
                </Card>
              </div>

              {/* Recent Users Table */}
              <div className="bg-white dark:bg-neutral-800 rounded-xl border border-neutral-200 dark:border-neutral-700 shadow-sm p-6">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-bold text-neutral-800 dark:text-neutral-100">
                    Recent Registrations
                  </h2>
                  <Button
                    size="sm"
                    variant="light"
                    color="primary"
                    startContent={<IconRefresh className="w-4 h-4" />}
                    onPress={fetchStats}
                    isLoading={loadingStats}
                  >
                    Refresh
                  </Button>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-neutral-200 dark:border-neutral-700 text-xs font-bold uppercase text-neutral-400 tracking-wider">
                        <th className="py-3 px-4">User</th>
                        <th className="py-3 px-4">Role</th>
                        <th className="py-3 px-4">Status</th>
                        <th className="py-3 px-4">Registered</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-100 dark:divide-neutral-700/60">
                      {stats?.recent_users.map((u) => (
                        <tr key={u.id} className="hover:bg-neutral-50 dark:hover:bg-neutral-700/30">
                          <td className="py-3 px-4">
                            <p className="font-semibold text-neutral-800 dark:text-neutral-200">{u.name}</p>
                            <p className="text-xs text-neutral-400">{u.email}</p>
                          </td>
                          <td className="py-3 px-4">
                            <Chip
                              size="sm"
                              color={u.role === "ADMIN" ? "secondary" : "primary"}
                              variant="flat"
                            >
                              {u.role}
                            </Chip>
                          </td>
                          <td className="py-3 px-4">
                            <Chip
                              size="sm"
                              color={u.is_active ? "success" : "danger"}
                              variant="dot"
                            >
                              {u.is_active ? "Active" : "Deactivated"}
                            </Chip>
                          </td>
                          <td className="py-3 px-4 text-xs text-neutral-500">
                            {new Date(u.created_at).toLocaleDateString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: USER MANAGEMENT */}
          {selectedTab === "users" && (
            <div className="max-w-7xl mx-auto space-y-6">
              {/* Search & Filters */}
              <div className="bg-white dark:bg-neutral-800 rounded-xl border border-neutral-200 dark:border-neutral-700 p-4 shadow-sm flex flex-col md:flex-row items-center gap-4">
                <Input
                  size="sm"
                  placeholder="Search users by name or email..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  startContent={<IconSearch className="w-4 h-4 text-neutral-400" />}
                  isClearable
                  onClear={() => setSearchQuery("")}
                  className="w-full md:w-80"
                />

                <div className="flex items-center gap-2 w-full md:w-auto">
                  <select
                    value={roleFilter}
                    onChange={(e) => setRoleFilter(e.target.value)}
                    className="text-xs font-medium rounded-lg border border-neutral-300 dark:border-neutral-600 bg-white dark:bg-neutral-700 px-3 py-2 text-neutral-700 dark:text-neutral-200"
                  >
                    <option value="">All Roles</option>
                    <option value="USER">USER</option>
                    <option value="ADMIN">ADMIN</option>
                  </select>

                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="text-xs font-medium rounded-lg border border-neutral-300 dark:border-neutral-600 bg-white dark:bg-neutral-700 px-3 py-2 text-neutral-700 dark:text-neutral-200"
                  >
                    <option value="">All Statuses</option>
                    <option value="true">Active</option>
                    <option value="false">Deactivated</option>
                  </select>

                  <Button
                    size="sm"
                    color="primary"
                    variant="flat"
                    className="font-medium"
                    startContent={<IconRefresh className="w-4 h-4" />}
                    onPress={fetchUsers}
                    isLoading={loadingUsers}
                  >
                    Filter
                  </Button>
                </div>

                <div className="ml-auto text-xs font-medium text-neutral-400">
                  Total Users: {totalUsers}
                </div>
              </div>

              {/* Users Table */}
              <div className="bg-white dark:bg-neutral-800 rounded-xl border border-neutral-200 dark:border-neutral-700 shadow-sm overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-neutral-200 dark:border-neutral-700 text-xs font-bold uppercase text-neutral-400 tracking-wider bg-slate-50/50 dark:bg-neutral-900/50">
                        <th className="py-3 px-4">User</th>
                        <th className="py-3 px-4">Role</th>
                        <th className="py-3 px-4">Status</th>
                        <th className="py-3 px-4">Registered Date</th>
                        <th className="py-3 px-4 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-100 dark:divide-neutral-700/60">
                      {loadingUsers ? (
                        <tr>
                          <td colSpan={5} className="py-12 text-center text-neutral-400">
                            Loading users...
                          </td>
                        </tr>
                      ) : users.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="py-12 text-center text-neutral-400">
                            No users found matching query.
                          </td>
                        </tr>
                      ) : (
                        users.map((u) => {
                          const isSelf = u.id === currentUser.id;
                          return (
                            <tr key={u.id} className="hover:bg-neutral-50 dark:hover:bg-neutral-700/30">
                              <td className="py-3 px-4">
                                <p className="font-semibold text-neutral-800 dark:text-neutral-200">
                                  {u.name} {isSelf && <span className="text-xs text-cyan-600">(You)</span>}
                                </p>
                                <p className="text-xs text-neutral-400">{u.email}</p>
                              </td>
                              <td className="py-3 px-4">
                                <Chip
                                  size="sm"
                                  color={u.role === "ADMIN" ? "secondary" : "primary"}
                                  variant="flat"
                                >
                                  {u.role}
                                </Chip>
                              </td>
                              <td className="py-3 px-4">
                                <Chip
                                  size="sm"
                                  color={u.is_active ? "success" : "danger"}
                                  variant="dot"
                                >
                                  {u.is_active ? "Active" : "Deactivated"}
                                </Chip>
                              </td>
                              <td className="py-3 px-4 text-xs text-neutral-500">
                                {new Date(u.created_at).toLocaleDateString()}
                              </td>
                              <td className="py-3 px-4 text-right space-x-2">
                                <Button
                                  size="sm"
                                  variant="light"
                                  color="primary"
                                  onPress={() => handleViewUserDetail(u.id)}
                                >
                                  Details
                                </Button>

                                <Button
                                  size="sm"
                                  variant="flat"
                                  color={u.is_active ? "danger" : "success"}
                                  disabled={isSelf}
                                  onPress={() => handleToggleStatus(u)}
                                >
                                  {u.is_active ? "Deactivate" : "Activate"}
                                </Button>

                                <Button
                                  size="sm"
                                  variant="flat"
                                  color={u.role === "ADMIN" ? "default" : "secondary"}
                                  disabled={isSelf}
                                  onPress={() => handleToggleRole(u)}
                                >
                                  {u.role === "ADMIN" ? "Revoke Admin" : "Make Admin"}
                                </Button>
                              </td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 3: ACTIVITY LOGS */}
          {selectedTab === "activity" && (
            <div className="max-w-7xl mx-auto space-y-6">
              <div className="bg-white dark:bg-neutral-800 rounded-xl border border-neutral-200 dark:border-neutral-700 shadow-sm p-6">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h2 className="text-lg font-bold text-neutral-800 dark:text-neutral-100">
                      Administrative Action History
                    </h2>
                    <p className="text-xs text-neutral-400 mt-0.5">
                      Audit trail recording administrator identity, action type, target account, and timestamps.
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="flat"
                    color="primary"
                    startContent={<IconRefresh className="w-4 h-4" />}
                    onPress={fetchActivityLogs}
                    isLoading={loadingLogs}
                  >
                    Refresh Logs
                  </Button>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-neutral-200 dark:border-neutral-700 text-xs font-bold uppercase text-neutral-400 tracking-wider bg-slate-50/50 dark:bg-neutral-900/50">
                        <th className="py-3 px-4">Timestamp</th>
                        <th className="py-3 px-4">Administrator</th>
                        <th className="py-3 px-4">Action</th>
                        <th className="py-3 px-4">Target User</th>
                        <th className="py-3 px-4">Details</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-100 dark:divide-neutral-700/60">
                      {loadingLogs ? (
                        <tr>
                          <td colSpan={5} className="py-12 text-center text-neutral-400">
                            Loading activity logs...
                          </td>
                        </tr>
                      ) : activityLogs.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="py-12 text-center text-neutral-400">
                            No administrative actions recorded yet.
                          </td>
                        </tr>
                      ) : (
                        activityLogs.map((log) => (
                          <tr key={log.id} className="hover:bg-neutral-50 dark:hover:bg-neutral-700/30">
                            <td className="py-3 px-4 text-xs text-neutral-500 whitespace-nowrap">
                              {new Date(log.created_at).toLocaleString()}
                            </td>
                            <td className="py-3 px-4">
                              <p className="font-semibold text-neutral-800 dark:text-neutral-200 text-xs">
                                {log.admin_name || "Unknown"}
                              </p>
                              <p className="text-[11px] text-neutral-400">{log.admin_email}</p>
                            </td>
                            <td className="py-3 px-4">
                              <Chip
                                size="sm"
                                color={
                                  log.action.includes("DEACTIVATE")
                                    ? "danger"
                                    : log.action.includes("ACTIVATE")
                                    ? "success"
                                    : "primary"
                                }
                                variant="flat"
                              >
                                {log.action}
                              </Chip>
                            </td>
                            <td className="py-3 px-4">
                              <p className="font-semibold text-neutral-800 dark:text-neutral-200 text-xs">
                                {log.target_user_name || log.target_user_id || "N/A"}
                              </p>
                              <p className="text-[11px] text-neutral-400">{log.target_user_email}</p>
                            </td>
                            <td className="py-3 px-4 text-xs text-neutral-600 dark:text-neutral-300">
                              {log.details || "—"}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: SYSTEM OVERVIEW */}
          {selectedTab === "overview" && (
            <div className="max-w-4xl mx-auto space-y-6">
              <div className="bg-white dark:bg-neutral-800 rounded-xl border border-neutral-200 dark:border-neutral-700 shadow-sm p-6">
                <div className="flex items-center justify-between mb-6">
                  <div>
                    <h2 className="text-lg font-bold text-neutral-800 dark:text-neutral-100 flex items-center gap-2">
                      <IconServer className="w-5 h-5 text-cyan-600" />
                      Application & System Overview
                    </h2>
                    <p className="text-xs text-neutral-400 mt-0.5">
                      Live application metrics and server health telemetry.
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="flat"
                    color="primary"
                    startContent={<IconRefresh className="w-4 h-4" />}
                    onPress={fetchOverview}
                    isLoading={loadingOverview}
                  >
                    Refresh Overview
                  </Button>
                </div>

                {overview && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="p-4 rounded-xl bg-neutral-50 dark:bg-neutral-900 border border-neutral-200/80 dark:border-neutral-700/60">
                      <p className="text-xs font-semibold text-neutral-400 uppercase">System Status</p>
                      <p className="text-lg font-bold text-green-600 dark:text-green-400 flex items-center gap-1.5 mt-1">
                        <span className="w-2.5 h-2.5 rounded-full bg-green-500 animate-pulse"></span>
                        {overview.status} ({overview.uptime_status})
                      </p>
                    </div>

                    <div className="p-4 rounded-xl bg-neutral-50 dark:bg-neutral-900 border border-neutral-200/80 dark:border-neutral-700/60">
                      <p className="text-xs font-semibold text-neutral-400 uppercase">Environment</p>
                      <p className="text-lg font-bold text-neutral-800 dark:text-neutral-200 mt-1 capitalize">
                        {overview.environment}
                      </p>
                    </div>

                    <div className="p-4 rounded-xl bg-neutral-50 dark:bg-neutral-900 border border-neutral-200/80 dark:border-neutral-700/60">
                      <p className="text-xs font-semibold text-neutral-400 uppercase">Database Driver</p>
                      <p className="text-lg font-bold text-neutral-800 dark:text-neutral-200 mt-1 uppercase">
                        {overview.database_url_scheme}
                      </p>
                    </div>

                    <div className="p-4 rounded-xl bg-neutral-50 dark:bg-neutral-900 border border-neutral-200/80 dark:border-neutral-700/60">
                      <p className="text-xs font-semibold text-neutral-400 uppercase">Live WebSocket Connections</p>
                      <p className="text-lg font-bold text-cyan-600 dark:text-cyan-400 mt-1">
                        {overview.active_connections_ws}
                      </p>
                    </div>

                    <div className="p-4 rounded-xl bg-neutral-50 dark:bg-neutral-900 border border-neutral-200/80 dark:border-neutral-700/60">
                      <p className="text-xs font-semibold text-neutral-400 uppercase">Total Conversations</p>
                      <p className="text-lg font-bold text-neutral-800 dark:text-neutral-200 mt-1">
                        {overview.total_conversations}
                      </p>
                    </div>

                    <div className="p-4 rounded-xl bg-neutral-50 dark:bg-neutral-900 border border-neutral-200/80 dark:border-neutral-700/60">
                      <p className="text-xs font-semibold text-neutral-400 uppercase">Total Messages Stored</p>
                      <p className="text-lg font-bold text-neutral-800 dark:text-neutral-200 mt-1">
                        {overview.total_messages}
                      </p>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* User Details Modal */}
      <Modal isOpen={isDetailOpen} onOpenChange={onDetailOpenChange}>
        <ModalContent>
          {(onClose) => (
            <>
              <ModalHeader className="flex flex-col gap-1">User Details</ModalHeader>
              <ModalBody>
                {selectedUserDetail && (
                  <div className="space-y-4 text-sm">
                    <div className="flex items-center gap-3 p-3 bg-neutral-50 dark:bg-neutral-800 rounded-lg">
                      <div className="w-12 h-12 rounded-full bg-cyan-600 text-white font-bold flex items-center justify-center text-base">
                        {selectedUserDetail.user.name.slice(0, 2).toUpperCase()}
                      </div>
                      <div>
                        <h3 className="font-bold text-neutral-900 dark:text-neutral-100">
                          {selectedUserDetail.user.name}
                        </h3>
                        <p className="text-xs text-neutral-400">{selectedUserDetail.user.email}</p>
                        <p className="text-[11px] text-neutral-400 mt-0.5">ID: {selectedUserDetail.user.id}</p>
                      </div>
                    </div>

                    <div className="grid grid-cols-3 gap-2 text-center">
                      <div className="p-3 bg-neutral-50 dark:bg-neutral-800 rounded-lg">
                        <p className="text-xs text-neutral-400">Contacts</p>
                        <p className="text-lg font-bold text-neutral-800 dark:text-neutral-200">
                          {selectedUserDetail.connections_count}
                        </p>
                      </div>
                      <div className="p-3 bg-neutral-50 dark:bg-neutral-800 rounded-lg">
                        <p className="text-xs text-neutral-400">Messages Sent</p>
                        <p className="text-lg font-bold text-neutral-800 dark:text-neutral-200">
                          {selectedUserDetail.messages_count}
                        </p>
                      </div>
                      <div className="p-3 bg-neutral-50 dark:bg-neutral-800 rounded-lg">
                        <p className="text-xs text-neutral-400">Conversations</p>
                        <p className="text-lg font-bold text-neutral-800 dark:text-neutral-200">
                          {selectedUserDetail.conversations_count}
                        </p>
                      </div>
                    </div>

                    <div className="space-y-1 text-xs text-neutral-500">
                      <p>
                        <span className="font-semibold">Role:</span> {selectedUserDetail.user.role}
                      </p>
                      <p>
                        <span className="font-semibold">Account Status:</span>{" "}
                        {selectedUserDetail.user.is_active ? "Active" : "Deactivated"}
                      </p>
                      <p>
                        <span className="font-semibold">Registration Date:</span>{" "}
                        {new Date(selectedUserDetail.user.created_at).toLocaleString()}
                      </p>
                    </div>
                  </div>
                )}
              </ModalBody>
              <ModalFooter>
                <Button color="primary" variant="flat" onPress={onClose}>
                  Close
                </Button>
              </ModalFooter>
            </>
          )}
        </ModalContent>
      </Modal>
    </div>
  );
}

