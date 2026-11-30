import { useState } from "react";
import {
  Box,
  Fab,
  Drawer,
  Typography,
  IconButton,
  TextField,
  Paper,
  Avatar,
  CircularProgress,
} from "@mui/material";
import SmartToyOutlinedIcon from "@mui/icons-material/SmartToyOutlined";
import CloseOutlinedIcon from "@mui/icons-material/CloseOutlined";
import SendOutlinedIcon from "@mui/icons-material/SendOutlined";
import AutoAwesomeOutlinedIcon from "@mui/icons-material/AutoAwesomeOutlined";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
}

export default function AiAssistant() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "1",
      role: "assistant",
      content:
        "Hello! I'm your QMS AI Assistant. I can help you with document queries, compliance questions, and workflow guidance. How can I assist you today?",
      timestamp: new Date(),
    },
  ]);
  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);

  const handleSend = async () => {
    if (!input.trim()) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: input,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsTyping(true);

    // Simulate AI response (replace with actual API call)
    setTimeout(() => {
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content:
          "I understand your question. This is a simulated response. In production, this would connect to your AI backend service for intelligent QMS assistance.",
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, assistantMessage]);
      setIsTyping(false);
    }, 1500);
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <>
      {/* Floating Action Button */}
      <Fab
        color="primary"
        aria-label="ai assistant"
        onClick={() => setOpen(true)}
        sx={{
          position: "fixed",
          bottom: 24,
          right: 24,
          bgcolor: "var(--q-em)",
          boxShadow: "0 8px 16px rgba(31, 111, 235, 0.3)",
          "&:hover": {
            bgcolor: "var(--q-em)",
            boxShadow: "0 12px 24px rgba(31, 111, 235, 0.4)",
          },
        }}
      >
        <SmartToyOutlinedIcon />
      </Fab>

      {/* Drawer */}
      <Drawer
        anchor="right"
        open={open}
        onClose={() => setOpen(false)}
        PaperProps={{
          sx: {
            width: { xs: "100%", sm: 400 },
            borderLeft: "1px solid var(--q-edge)",
          },
        }}
      >
        <Box
          sx={{
            height: "100%",
            display: "flex",
            flexDirection: "column",
            bgcolor: "var(--q-slab)",
          }}
        >
          {/* Header */}
          <Box
            sx={{
              p: 3,
              bgcolor: "var(--q-surface)",
              borderBottom: "1px solid var(--q-edge)",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
            }}
          >
            <Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
              <Box
                sx={{
                  width: 40,
                  height: 40,
                  borderRadius: 2,
                  bgcolor: "var(--q-em-soft)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <AutoAwesomeOutlinedIcon sx={{ color: "var(--q-em)", fontSize: 20 }} />
              </Box>
              <Box>
                <Typography
                  variant="subtitle1"
                  sx={{ fontWeight: 600, color: "var(--q-ink)" }}
                >
                  QMS AI Assistant
                </Typography>
                <Typography variant="caption" sx={{ color: "var(--q-steel)" }}>
                  Powered by AI
                </Typography>
              </Box>
            </Box>
            <IconButton onClick={() => setOpen(false)} size="small">
              <CloseOutlinedIcon />
            </IconButton>
          </Box>

          {/* Messages Area */}
          <Box
            sx={{
              flex: 1,
              overflowY: "auto",
              p: 2,
              display: "flex",
              flexDirection: "column",
              gap: 2,
            }}
          >
            {messages.map((message) => (
              <Box
                key={message.id}
                sx={{
                  display: "flex",
                  gap: 1.5,
                  alignItems: "flex-start",
                  flexDirection: message.role === "user" ? "row-reverse" : "row",
                }}
              >
                {/* Avatar */}
                <Avatar
                  sx={{
                    width: 32,
                    height: 32,
                    bgcolor:
                      message.role === "assistant" ? "var(--q-em-soft)" : "var(--q-slab2)",
                    color: message.role === "assistant" ? "var(--q-em)" : "var(--q-steel)",
                    fontSize: "0.875rem",
                  }}
                >
                  {message.role === "assistant" ? (
                    <SmartToyOutlinedIcon fontSize="small" />
                  ) : (
                    "U"
                  )}
                </Avatar>

                {/* Message Bubble */}
                <Paper
                  elevation={0}
                  sx={{
                    p: 2,
                    maxWidth: "75%",
                    borderRadius: 2,
                    bgcolor:
                      message.role === "assistant" ? "var(--q-surface)" : "var(--q-em-soft)",
                    border: "1px solid var(--q-edge)",
                  }}
                >
                  <Typography
                    variant="body2"
                    sx={{
                      color: "var(--q-ink)",
                      lineHeight: 1.6,
                      fontSize: "0.875rem",
                    }}
                  >
                    {message.content}
                  </Typography>
                  <Typography
                    variant="caption"
                    sx={{
                      color: "var(--q-steel)",
                      display: "block",
                      mt: 0.5,
                    }}
                  >
                    {message.timestamp.toLocaleTimeString([], {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </Typography>
                </Paper>
              </Box>
            ))}

            {/* Typing Indicator */}
            {isTyping && (
              <Box sx={{ display: "flex", gap: 1.5, alignItems: "center" }}>
                <Avatar
                  sx={{
                    width: 32,
                    height: 32,
                    bgcolor: "var(--q-em-soft)",
                    color: "var(--q-em)",
                  }}
                >
                  <SmartToyOutlinedIcon fontSize="small" />
                </Avatar>
                <Paper
                  elevation={0}
                  sx={{
                    p: 2,
                    borderRadius: 2,
                    bgcolor: "var(--q-surface)",
                    border: "1px solid var(--q-edge)",
                  }}
                >
                  <CircularProgress size={16} thickness={4} />
                </Paper>
              </Box>
            )}
          </Box>

          {/* Input Area */}
          <Box
            sx={{
              p: 2,
              bgcolor: "var(--q-surface)",
              borderTop: "1px solid var(--q-edge)",
            }}
          >
            <Box sx={{ display: "flex", gap: 1 }}>
              <TextField
                fullWidth
                multiline
                maxRows={3}
                placeholder="Ask me anything about QMS..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyPress={handleKeyPress}
                size="small"
                sx={{
                  "& .MuiOutlinedInput-root": {
                    borderRadius: 2,
                    bgcolor: "var(--q-slab)",
                  },
                }}
              />
              <IconButton
                color="primary"
                onClick={handleSend}
                disabled={!input.trim() || isTyping}
                sx={{
                  bgcolor: "var(--q-em)",
                  color: "var(--q-on-accent)",
                  "&:hover": {
                    bgcolor: "var(--q-em)",
                  },
                  "&.Mui-disabled": {
                    bgcolor: "var(--q-slab2)",
                    color: "var(--q-steel)",
                  },
                }}
              >
                <SendOutlinedIcon />
              </IconButton>
            </Box>

            {/* Quick Actions */}
            <Box sx={{ display: "flex", gap: 1, mt: 1.5, flexWrap: "wrap" }}>
              <Paper
                elevation={0}
                onClick={() => setInput("What documents need review?")}
                sx={{
                  px: 1.5,
                  py: 0.75,
                  borderRadius: 2,
                  border: "1px solid var(--q-edge)",
                  cursor: "pointer",
                  "&:hover": {
                    bgcolor: "var(--q-slab2)",
                    borderColor: "var(--q-em)",
                  },
                }}
              >
                <Typography
                  variant="caption"
                  sx={{ color: "var(--q-mute)", fontWeight: 500 }}
                >
                  📋 Documents to review
                </Typography>
              </Paper>
              <Paper
                elevation={0}
                onClick={() => setInput("Show my pending tasks")}
                sx={{
                  px: 1.5,
                  py: 0.75,
                  borderRadius: 2,
                  border: "1px solid var(--q-edge)",
                  cursor: "pointer",
                  "&:hover": {
                    bgcolor: "var(--q-slab2)",
                    borderColor: "var(--q-em)",
                  },
                }}
              >
                <Typography
                  variant="caption"
                  sx={{ color: "var(--q-mute)", fontWeight: 500 }}
                >
                  ✅ My tasks
                </Typography>
              </Paper>
            </Box>
          </Box>
        </Box>
      </Drawer>
    </>
  );
}
