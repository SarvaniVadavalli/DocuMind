export default function Sidebar({
  conversations,
  activeId,
  isOpen,
  onClose,
  onNewChat,
  onSelect,
}) {
  return (
    <>
      {isOpen && <div className="sidebar-backdrop" onClick={onClose} />}
      <aside className={`sidebar ${isOpen ? "sidebar-open" : ""}`}>
        <button type="button" className="new-chat-btn" onClick={onNewChat}>
          + New chat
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
      </aside>
    </>
  );
}
