import { useEffect, useRef, useState } from "react";

export default function Sidebar({
  conversations,
  activeId,
  profile,
  isOpen,
  onClose,
  onNewChat,
  onSelect,
  onRename,
  onLogout,
}) {
  const [profileOpen, setProfileOpen] = useState(false);
  const [menuChatId, setMenuChatId] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [renaming, setRenaming] = useState(false);
  const [renameError, setRenameError] = useState("");
  const profileRef = useRef(null);
  const menuRef = useRef(null);
  const renameInputRef = useRef(null);
  const savingRef = useRef(false);

  useEffect(() => {
    if (!profileOpen) return;

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        setProfileOpen(false);
      }
    }

    function handleMouseDown(event) {
      if (profileRef.current && !profileRef.current.contains(event.target)) {
        setProfileOpen(false);
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handleMouseDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handleMouseDown);
    };
  }, [profileOpen]);

  useEffect(() => {
    if (!menuChatId) return;

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        setMenuChatId(null);
      }
    }

    function handleMouseDown(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuChatId(null);
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handleMouseDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handleMouseDown);
    };
  }, [menuChatId]);

  useEffect(() => {
    if (editingId && renameInputRef.current) {
      renameInputRef.current.focus();
      renameInputRef.current.select();
    }
  }, [editingId]);

  function startRename(conv) {
    setMenuChatId(null);
    setRenameError("");
    setEditingId(conv.id);
    setEditingTitle(conv.title);
  }

  function cancelRename() {
    if (savingRef.current) return;
    setEditingId(null);
    setEditingTitle("");
  }

  async function commitRename(conv) {
    if (savingRef.current) return;
    const trimmed = editingTitle.trim();
    if (!trimmed || trimmed === conv.title) {
      cancelRename();
      return;
    }

    savingRef.current = true;
    setRenaming(true);
    setRenameError("");
    try {
      await onRename(conv.id, trimmed);
      setEditingId(null);
      setEditingTitle("");
    } catch (err) {
      setRenameError(err?.message || "Failed to rename chat.");
      setEditingId(null);
      setEditingTitle("");
    } finally {
      savingRef.current = false;
      setRenaming(false);
    }
  }

  const joinedLabel = profile?.joined_at
    ? new Date(profile.joined_at).toLocaleDateString()
    : null;

  return (
    <>
      {isOpen && <div className="sidebar-backdrop" onClick={onClose} />}
      <aside className={`sidebar ${isOpen ? "sidebar-open" : ""}`}>
        <button type="button" className="new-chat-btn" onClick={onNewChat}>
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 20h9" />
            <path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z" />
          </svg>
          <span>New chat</span>
        </button>

        {renameError && (
          <p className="rename-error" role="alert">
            {renameError}
          </p>
        )}

        <nav className="conv-list" aria-label="Conversations">
          {conversations.map((conv) => {
            const isActive = conv.id === activeId;
            const isEditing = editingId === conv.id;
            const isMenuOpen = menuChatId === conv.id;

            return (
              <div
                key={conv.id}
                className={`conv-row ${isActive ? "conv-active" : ""}`}
              >
                {isEditing ? (
                  <input
                    ref={renameInputRef}
                    type="text"
                    maxLength={100}
                    className="conv-rename-input"
                    value={editingTitle}
                    disabled={renaming}
                    aria-label="Rename chat"
                    onChange={(e) => setEditingTitle(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        commitRename(conv);
                      } else if (e.key === "Escape") {
                        e.preventDefault();
                        cancelRename();
                      }
                    }}
                    onBlur={cancelRename}
                  />
                ) : (
                  <>
                    <button
                      type="button"
                      className="conv-item"
                      onClick={() => onSelect(conv.id)}
                      title={conv.title}
                    >
                      {conv.title}
                    </button>
                    <div
                      className="conv-menu-wrap"
                      ref={isMenuOpen ? menuRef : null}
                    >
                      <button
                        type="button"
                        className="conv-menu-btn"
                        aria-label={`Options for ${conv.title}`}
                        aria-expanded={isMenuOpen}
                        onClick={(e) => {
                          e.stopPropagation();
                          setRenameError("");
                          setMenuChatId((prev) =>
                            prev === conv.id ? null : conv.id
                          );
                        }}
                      >
                        <svg
                          width="15"
                          height="15"
                          viewBox="0 0 24 24"
                          fill="currentColor"
                          aria-hidden="true"
                        >
                          <circle cx="5" cy="12" r="2" />
                          <circle cx="12" cy="12" r="2" />
                          <circle cx="19" cy="12" r="2" />
                        </svg>
                      </button>

                      {isMenuOpen && (
                        <div className="conv-menu" role="menu">
                          <button
                            type="button"
                            className="conv-menu-item"
                            role="menuitem"
                            onClick={(e) => {
                              e.stopPropagation();
                              startRename(conv);
                            }}
                          >
                            Rename
                          </button>
                        </div>
                      )}
                    </div>
                  </>
                )}
              </div>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="profile-wrap" ref={profileRef}>
            {profileOpen && (
              <div
                className="profile-panel"
                role="dialog"
                aria-label="User profile"
              >
                {profile?.name && (
                  <div className="profile-field">
                    <span className="profile-label">Name</span>
                    <span className="profile-value">{profile.name}</span>
                  </div>
                )}
                <div className="profile-field">
                  <span className="profile-label">Email</span>
                  <span className="profile-value">
                    {profile?.email ?? "Loading..."}
                  </span>
                </div>
                {joinedLabel && (
                  <div className="profile-field">
                    <span className="profile-label">Joined</span>
                    <span className="profile-value">{joinedLabel}</span>
                  </div>
                )}
              </div>
            )}

            <button
              type="button"
              className="profile-btn"
              onClick={() => setProfileOpen((prev) => !prev)}
              aria-expanded={profileOpen}
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                <circle cx="12" cy="7" r="4" />
              </svg>
              <span className="profile-btn-text">
                {profile?.name || profile?.email || "Profile"}
              </span>
            </button>
          </div>

          <button type="button" className="logout-btn" onClick={onLogout}>
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
              <polyline points="16 17 21 12 16 7" />
              <line x1="21" y1="12" x2="9" y2="12" />
            </svg>
            <span>Logout</span>
          </button>
        </div>
      </aside>
    </>
  );
}
