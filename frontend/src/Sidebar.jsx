import { useEffect, useRef, useState } from "react";

export default function Sidebar({
  conversations,
  activeId,
  profile,
  isOpen,
  onClose,
  onNewChat,
  onSelect,
  onLogout,
}) {
  const [profileOpen, setProfileOpen] = useState(false);
  const profileRef = useRef(null);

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

        <nav className="conv-list" aria-label="Conversations">
          {conversations.map((conv) => (
            <button
              key={conv.id}
              type="button"
              className={`conv-item ${conv.id === activeId ? "conv-active" : ""}`}
              onClick={() => onSelect(conv.id)}
              title={conv.title}
            >
              {conv.title}
            </button>
          ))}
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
