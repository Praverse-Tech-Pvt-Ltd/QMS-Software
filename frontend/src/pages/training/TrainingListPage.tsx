import {
  Box,
  Button,
  TextField,
  Typography,
  Chip,
  InputAdornment,
  Alert,
  CircularProgress,
  Tabs,
  Tab,
} from "@mui/material";
import { useEffect, useMemo, useState } from "react";
import SearchIcon from "@mui/icons-material/Search";
import FilterListIcon from "@mui/icons-material/FilterList";
import AddIcon from "@mui/icons-material/Add";
import { useNavigate } from "react-router-dom";

// Standard Imports
import PermissionDeniedDialog from "../../components/common/PermissionDeniedDialog";
import ModuleTable, {
  type ColumnDef,
} from "../../components/common/ModuleTable";
import {
  trainingService,
  type TrainingPlan,
} from "../../services/training.service";
import { useRole } from "../../app/providers/RoleProvider";
import { permissionService } from "../../services/permission.service";
import TrainingCalendarView from "../../components/training/TrainingCalendarView";

// Filter Options
const STATUS_FILTERS = ["All", "Draft", "Active", "Obsolete"];

export default function TrainingListPage() {
  const navigate = useNavigate();
  const { role } = useRole();

  // Data State
  const [rows, setRows] = useState<TrainingPlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [permissionDenied, setPermissionDenied] = useState<{
    open: boolean;
    message: string;
  }>({ open: false, message: "" });

  // Filter States
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [tab, setTab] = useState(0);

  // Fetch Data
  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const data = await trainingService.list();
      setRows(data);
    } catch (err) {
      console.error("Failed to load Training Plans", err);
      setError("Failed to connect to the server.");
    } finally {
      setLoading(false);
    }
  };

  const handleCreateNew = () => {
    const canCreate = role
      ? permissionService.can(role, "training", "create")
      : false;

    if (!canCreate) {
      setPermissionDenied({
        open: true,
        message: `You don't have permission to create training records. Role: ${role || "Unknown"}`,
      });
      return;
    }
    navigate("/training/new");
  };

  // Filter Logic
  const filteredRows = useMemo(() => {
    return rows.filter((r) => {
      const searchString = searchTerm.toLowerCase();
      const idString = String(r.id);
      const matchesSearch =
        r.title.toLowerCase().includes(searchString) ||
        idString.includes(searchString);

      let matchesStatus = true;
      if (statusFilter !== "All") {
        const currentStatus = String((r as any).status).toUpperCase();
        matchesStatus = currentStatus === statusFilter.toUpperCase();

        if (statusFilter === "Draft") {
          matchesStatus = currentStatus === "DRAFT";
        } else if (statusFilter === "Active") {
          matchesStatus = currentStatus === "ACTIVE";
        } else if (statusFilter === "Obsolete") {
          matchesStatus = currentStatus === "OBSOLETE";
        } else {
          matchesStatus = currentStatus === statusFilter.toUpperCase();
        }
      }

      return matchesSearch && matchesStatus;
    });
  }, [rows, searchTerm, statusFilter]);

  // COLUMN DEFINITIONS
  const columns: ColumnDef<TrainingPlan>[] = [
    {
      field: "id",
      headerName: "TRAINING ID",
      width: 140,
      renderCell: (row) => (
        <Typography
          variant="body2"
          sx={{
            color: "var(--q-em)",
            fontWeight: 700,
            cursor: "pointer",
            fontSize: "0.875rem",
          }}
          // ✅ REDIRECT USING THE "PLAN-" FORMAT
          onClick={() =>
            navigate(`/training/PLAN-${row.id}`)
          }
        >
          {`PLAN-${row.id}`}
        </Typography>
      ),
    },
    { field: "title", headerName: "TITLE", width: "25%" },
    { field: "department", headerName: "DEPARTMENT" },
    {
      field: "status",
      headerName: "STATUS",
      renderCell: (row) => (
        <Chip
          label={String(row.status)}
          size="small"
          sx={{
            bgcolor:
              (row as any).status === "ACTIVE"
                ? "var(--q-em-soft)"
                : (row as any).status === "DRAFT"
                  ? "var(--q-slab2)"
                  : "var(--q-red-soft)",
            color:
              (row as any).status === "ACTIVE"
                ? "var(--q-em)"
                : (row as any).status === "DRAFT"
                  ? "var(--q-slab2)"
                  : "var(--q-red)",
            fontWeight: 700,
            fontSize: "0.75rem",
            borderRadius: 1,
          }}
        />
      ),
    },
    {
      field: "duration_minutes",
      headerName: "DURATION (MIN)",
      renderCell: (row) =>
        (row as any).duration_minutes || (row as any).duration || "-",
    },
    {
      field: "completionRate" as any,
      headerName: "COMPLETION",
      width: 200,
      renderCell: (row) => {
        const rate = (row as any).completionRate || 0;
        return (
          <Box sx={{ display: "flex", alignItems: "center" }}>
            <Box sx={{ width: "100%", mr: 1 }}>
              <div
                style={{
                  height: 8,
                  width: "100%",
                  backgroundColor: "var(--q-edge)",
                  borderRadius: 4,
                }}
              >
                <div
                  style={{
                    height: "100%",
                    width: `${rate}%`,
                    backgroundColor:
                      rate === 100
                        ? "var(--q-em)"
                        : rate === 0
                          ? "var(--q-edge)"
                          : "var(--q-em)",
                    borderRadius: 4,
                  }}
                />
              </div>
            </Box>
            <Box sx={{ minWidth: 35 }}>
              <Typography
                variant="caption"
                sx={{ fontWeight: 600, color: "var(--q-mute)" }}
              >
                {`${Math.round(rate)}%`}
              </Typography>
            </Box>
          </Box>
        );
      },
    },
  ];

  return (
    <Box sx={{ p: 3, bgcolor: "var(--q-slab)", minHeight: "100vh" }}>
      {/* Header */}
      <Box
        sx={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          mb: 3,
        }}
      >
        <Box>
          <Typography variant="h5" sx={{ fontWeight: 800, color: "var(--q-ink)" }}>
            Training / Learning Management System
          </Typography>
          <Typography variant="body2" sx={{ mt: 0.5, color: "var(--q-mute)" }}>
            Manage training assignments, track completion, and maintain
            qualification records
          </Typography>
        </Box>
        <Button
          variant="contained"
          startIcon={<AddIcon />}
          onClick={handleCreateNew}
          sx={{
            bgcolor: "var(--q-em)",
            textTransform: "none",
            fontWeight: 600,
            borderRadius: 2,
            boxShadow: "0 4px 6px -1px rgba(0, 0, 0, 0.1)",
          }}
        >
          Create New
        </Button>
      </Box>

      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 3, borderBottom: "1px solid var(--q-edge)" }}>
        <Tab label="Plans" />
        <Tab label="Calendar" />
      </Tabs>

      {tab === 1 ? (
        <TrainingCalendarView />
      ) : loading ? (
        <Box sx={{ p: 5, textAlign: "center" }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Box sx={{ p: 5 }}>
          <Alert severity="error">{error}</Alert>
        </Box>
      ) : (
        <>
      {/* Filters */}
      <Box
        sx={{
          bgcolor: "var(--q-surface)",
          p: 2,
          borderRadius: 3,
          boxShadow: "0px 1px 3px rgba(0,0,0,0.05)",
          mb: 3,
          border: "1px solid var(--q-edge)",
        }}
      >
        <TextField
          fullWidth
          placeholder="Search training courses..."
          size="small"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          slotProps={{
            input: {
              startAdornment: (
                <InputAdornment position="start">
                  <SearchIcon sx={{ color: "var(--q-steel)" }} />
                </InputAdornment>
              ),
              endAdornment: (
                <Button
                  startIcon={<FilterListIcon />}
                  sx={{
                    textTransform: "none",
                    color: "var(--q-mute)",
                    fontWeight: 600,
                  }}
                >
                  Filters
                </Button>
              ),
            },
          }}
          sx={{
            mb: 2,
            "& .MuiOutlinedInput-root": {
              bgcolor: "var(--q-slab)",
              borderRadius: 2,
              "& fieldset": { borderColor: "var(--q-edge)" },
            },
          }}
        />

        <Box sx={{ display: "flex", gap: 1, alignItems: "center" }}>
          <Typography
            variant="body2"
            sx={{
              fontWeight: 600,
              color: "var(--q-mute)",
              mr: 1,
              fontSize: "0.85rem",
            }}
          >
            Status:
          </Typography>
          {STATUS_FILTERS.map((status) => (
            <Chip
              key={status}
              label={status}
              onClick={() => setStatusFilter(status)}
              sx={{
                borderRadius: 2,
                height: 28,
                bgcolor: statusFilter === status ? "var(--q-slab)" : "var(--q-slab2)",
                color: statusFilter === status ? "var(--q-surface)" : "var(--q-steel)",
                fontWeight: 600,
                fontSize: "0.8rem",
                cursor: "pointer",
                border: "1px solid",
                borderColor:
                  statusFilter === status ? "var(--q-slab)" : "transparent",
                "&:hover": {
                  bgcolor: statusFilter === status ? "var(--q-slab)" : "var(--q-edge)",
                },
              }}
            />
          ))}
        </Box>
      </Box>

      {/* Table */}
      <ModuleTable
        columns={columns}
        rows={filteredRows}
        onView={
          role !== "Viewer"
            ? (id) => {
                // ✅ REDIRECT USING THE "PLAN-" FORMAT ON ROW CLICK
                navigate(`/training/PLAN-${id}`);
              }
            : undefined
        }
      />
        </>
      )}

      <PermissionDeniedDialog
        open={permissionDenied.open}
        onClose={() => setPermissionDenied({ open: false, message: "" })}
        message={permissionDenied.message}
      />
    </Box>
  );
}