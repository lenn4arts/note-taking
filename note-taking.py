from datetime import datetime
from collections import deque
import hashlib

# ============================================================
# NODE DEFINITIONS
# ============================================================

class NoteNode:
    """Node untuk Doubly Linked List (chronological & alphabetical)"""
    def __init__(self, note):
        self.note = note
        self.prev_chrono = None
        self.next_chrono = None
        self.prev_alpha = None
        self.next_alpha = None

class TagNode:
    """Node untuk multi-linked list per tag"""
    def __init__(self, note):
        self.note = note
        self.next = None  # next note dengan tag yang sama


# ============================================================
# NOTE CLASS
# ============================================================

class Note:
    def __init__(self, note_id: str, title: str, content: str):
        self.note_id = note_id
        self.title = title
        self.content = content
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self.tags: list[str] = []           # multiple tags per note
        self.sync_status = "unsynced"       # "synced" | "unsynced" | "pending"

    def __repr__(self):
        return f"Note(id={self.note_id}, title='{self.title}', tags={self.tags})"


# ============================================================
# TAG MULTI-LINKED LIST
# ============================================================

class TagLinkedList:
    """Setiap tag punya linked list sendiri → multi-linked by tag"""
    def __init__(self, tag_name: str):
        self.tag_name = tag_name
        self.head: TagNode | None = None
        self.size = 0

    def add_note(self, note: Note):
        new_node = TagNode(note)
        new_node.next = self.head
        self.head = new_node
        self.size += 1

    def remove_note(self, note_id: str):
        current = self.head
        prev = None
        while current:
            if current.note.note_id == note_id:
                if prev:
                    prev.next = current.next
                else:
                    self.head = current.next
                self.size -= 1
                return True
            prev = current
            current = current.next
        return False

    def get_all_notes(self) -> list[Note]:
        notes = []
        current = self.head
        while current:
            notes.append(current.note)
            current = current.next
        return notes

    def __repr__(self):
        notes = self.get_all_notes()
        return f"Tag '{self.tag_name}': {[n.title for n in notes]}"


# ============================================================
# DOUBLY LINKED LIST (Chronological & Alphabetical)
# ============================================================

class DoublyLinkedList:
    """
    Doubly linked list yang bisa diurutkan:
    - Chronological  → by created_at
    - Alphabetical   → by title
    """
    def __init__(self, mode: str = "chrono"):
        assert mode in ("chrono", "alpha"), "mode harus 'chrono' atau 'alpha'"
        self.mode = mode
        self.head: NoteNode | None = None
        self.tail: NoteNode | None = None
        self.size = 0

    def _get_key(self, node: NoteNode):
        if self.mode == "chrono":
            return node.note.created_at
        return node.note.title.lower()

    def _set_links(self, node: NoteNode, prev_node, next_node):
        if self.mode == "chrono":
            node.prev_chrono = prev_node
            node.next_chrono = next_node
        else:
            node.prev_alpha = prev_node
            node.next_alpha = next_node

    def _get_prev(self, node: NoteNode):
        return node.prev_chrono if self.mode == "chrono" else node.prev_alpha

    def _get_next(self, node: NoteNode):
        return node.next_chrono if self.mode == "chrono" else node.next_alpha

    def insert_sorted(self, note: Note):
        new_node = NoteNode(note)
        # List kosong
        if not self.head:
            self.head = self.tail = new_node
            self.size += 1
            return

        # Cari posisi yang tepat
        current = self.head
        while current and self._get_key(current) <= self._get_key(new_node):
            current = self._get_next(current)

        if not current:
            # Masukkan di akhir
            prev = self.tail
            self._set_links(new_node, prev, None)
            if prev:
                if self.mode == "chrono":
                    prev.next_chrono = new_node
                else:
                    prev.next_alpha = new_node
            self.tail = new_node
        else:
            # Masukkan sebelum current
            prev = self._get_prev(current)
            self._set_links(new_node, prev, current)
            if prev:
                if self.mode == "chrono":
                    prev.next_chrono = new_node
                else:
                    prev.next_alpha = new_node
            else:
                self.head = new_node
            if self.mode == "chrono":
                current.prev_chrono = new_node
            else:
                current.prev_alpha = new_node

        self.size += 1

    def remove(self, note_id: str) -> bool:
        current = self.head
        while current:
            if current.note.note_id == note_id:
                prev = self._get_prev(current)
                nxt  = self._get_next(current)
                if prev:
                    if self.mode == "chrono": prev.next_chrono = nxt
                    else: prev.next_alpha = nxt
                else:
                    self.head = nxt
                if nxt:
                    if self.mode == "chrono": nxt.prev_chrono = prev
                    else: nxt.prev_alpha = prev
                else:
                    self.tail = prev
                self.size -= 1
                return True
            current = self._get_next(current)
        return False

    def to_list(self) -> list[Note]:
        result = []
        current = self.head
        while current:
            result.append(current.note)
            current = self._get_next(current)
        return result

    def __repr__(self):
        return f"DLL({self.mode}): {[n.title for n in self.to_list()]}"


# ============================================================
# CIRCULAR BUFFER – Sync Status Tracking
# ============================================================

class SyncChange:
    def __init__(self, note_id: str, action: str, timestamp: datetime):
        self.note_id = note_id
        self.action = action          # "create" | "update" | "delete"
        self.timestamp = timestamp

    def __repr__(self):
        return f"[{self.timestamp.strftime('%H:%M:%S')}] {self.action} → {self.note_id}"


class CircularBuffer:
    """Fixed-size circular buffer untuk melacak recent changes"""
    def __init__(self, capacity: int = 10):
        self.buffer = deque(maxlen=capacity)
        self.capacity = capacity

    def record(self, note_id: str, action: str):
        change = SyncChange(note_id, action, datetime.now())
        self.buffer.append(change)

    def get_recent(self) -> list[SyncChange]:
        return list(self.buffer)

    def __repr__(self):
        return f"CircularBuffer(cap={self.capacity}): {list(self.buffer)}"


# ============================================================
# NOTE-TAKING APP (Facade)
# ============================================================

class NoteTakingApp:
    def __init__(self, sync_buffer_size: int = 10):
        # Storage utama
        self.notes: dict[str, Note] = {}

        # Tag → TagLinkedList (multi-linked by tag)
        self.tag_index: dict[str, TagLinkedList] = {}

        # Sorted views
        self.chrono_list = DoublyLinkedList(mode="chrono")
        self.alpha_list  = DoublyLinkedList(mode="alpha")

        # Sync tracker
        self.sync_buffer = CircularBuffer(capacity=sync_buffer_size)

    # ── helpers ──────────────────────────────────────────────
    def _generate_id(self, title: str) -> str:
        raw = f"{title}{datetime.now().isoformat()}"
        return hashlib.md5(raw.encode()).hexdigest()[:8]

    # ── CRUD ─────────────────────────────────────────────────
    def create_note(self, title: str, content: str, tags: list[str] = []) -> Note:
        note_id = self._generate_id(title)
        note = Note(note_id, title, content)
        note.tags = tags

        # Simpan ke dict
        self.notes[note_id] = note

        # Masukkan ke sorted lists
        self.chrono_list.insert_sorted(note)
        self.alpha_list.insert_sorted(note)

        # Daftarkan ke setiap tag
        for tag in tags:
            if tag not in self.tag_index:
                self.tag_index[tag] = TagLinkedList(tag)
            self.tag_index[tag].add_note(note)

        # Catat ke sync buffer
        note.sync_status = "pending"
        self.sync_buffer.record(note_id, "create")

        print(f"✅ Created: {note}")
        return note

    def update_note(self, note_id: str, title: str = None,
                    content: str = None, tags: list[str] = None):
        note = self.notes.get(note_id)
        if not note:
            print(f"❌ Note {note_id} tidak ditemukan.")
            return

        # Hapus dulu dari sorted lists
        self.chrono_list.remove(note_id)
        self.alpha_list.remove(note_id)

        # Hapus dari tag lama
        for old_tag in note.tags:
            if old_tag in self.tag_index:
                self.tag_index[old_tag].remove_note(note_id)

        # Update field
        if title:   note.title   = title
        if content: note.content = content
        if tags is not None: note.tags = tags
        note.updated_at   = datetime.now()
        note.sync_status  = "pending"

        # Masukkan kembali dengan data baru
        self.chrono_list.insert_sorted(note)
        self.alpha_list.insert_sorted(note)

        for tag in note.tags:
            if tag not in self.tag_index:
                self.tag_index[tag] = TagLinkedList(tag)
            self.tag_index[tag].add_note(note)

        self.sync_buffer.record(note_id, "update")
        print(f"✏️  Updated: {note}")

    def delete_note(self, note_id: str):
        note = self.notes.pop(note_id, None)
        if not note:
            print(f"❌ Note {note_id} tidak ditemukan.")
            return

        self.chrono_list.remove(note_id)
        self.alpha_list.remove(note_id)

        for tag in note.tags:
            if tag in self.tag_index:
                self.tag_index[tag].remove_note(note_id)

        self.sync_buffer.record(note_id, "delete")
        print(f"🗑️  Deleted: {note_id}")

    # ── VIEWS ────────────────────────────────────────────────
    def view_chronological(self):
        print("\n📅 Chronological View:")
        for i, n in enumerate(self.chrono_list.to_list(), 1):
            print(f"  {i}. [{n.created_at.strftime('%Y-%m-%d %H:%M:%S')}] {n.title}")

    def view_alphabetical(self):
        print("\n🔤 Alphabetical View:")
        for i, n in enumerate(self.alpha_list.to_list(), 1):
            print(f"  {i}. {n.title}")

    def view_by_tag(self, tag: str):
        tll = self.tag_index.get(tag)
        if not tll:
            print(f"🏷️  Tag '{tag}' tidak ditemukan.")
            return
        print(f"\n🏷️  Notes dengan tag '{tag}':")
        for i, n in enumerate(tll.get_all_notes(), 1):
            print(f"  {i}. {n.title}")

    def view_sync_log(self):
        print("\n🔄 Recent Sync Changes:")
        for ch in self.sync_buffer.get_recent():
            print(f"  {ch}")

    def mark_synced(self, note_id: str):
        note = self.notes.get(note_id)
        if note:
            note.sync_status = "synced"
            print(f"☁️  Note {note_id} marked as synced.")


# ============================================================
# DEMO
# ============================================================

if __name__ == "__main__":
    app = NoteTakingApp(sync_buffer_size=5)

    n1 = app.create_note("Belajar Python",   "List, dict, set...",         tags=["python", "belajar"])
    n2 = app.create_note("Algoritma Sorting", "Bubble, merge, quick...",   tags=["python", "algoritma"])
    n3 = app.create_note("Catatan Rapat",     "Agenda: sprint planning",   tags=["kerja"])
    n4 = app.create_note("Resep Nasi Goreng", "Bahan: nasi, telur, kecap", tags=["masak", "belajar"])

    app.view_chronological()
    app.view_alphabetical()
    app.view_by_tag("python")
    app.view_by_tag("belajar")

    print("\n--- Update note ---")
    app.update_note(n1.note_id, title="Belajar Python Lanjutan", tags=["python", "belajar", "advanced"])

    app.view_alphabetical()
    app.view_by_tag("advanced")
    app.view_sync_log()

    print("\n--- Delete note ---")
    app.delete_note(n3.note_id)
    app.view_chronological()
    app.view_sync_log()