import type {
  CachedWeatherSnapshot,
  FieldRecord,
  LocalImageDraftRecord,
  OfflineKnowledgePackCache,
  QueuedMutationRecord
} from "@geobal/shared-types";

const DB_NAME = "geobal-farmer-offline";
const DB_VERSION = 1;

const STORE_FIELDS = "farms";
const STORE_MUTATIONS = "mutations";
const STORE_IMAGES = "images";
const STORE_KB_PACKS = "knowledgePacks";
const STORE_WEATHER = "weatherSnapshots";

export interface OfflineStore {
  readonly backend: "indexeddb" | "memory";
  putFieldDraft(field: FieldRecord): Promise<void>;
  listFieldDrafts(): Promise<FieldRecord[]>;
  deleteFieldDraft(id: string): Promise<void>;
  putMutation(mutation: QueuedMutationRecord): Promise<void>;
  getMutation(id: string): Promise<QueuedMutationRecord | null>;
  listMutations(): Promise<QueuedMutationRecord[]>;
  deleteMutation(id: string): Promise<void>;
  putImageDraft(image: LocalImageDraftRecord): Promise<void>;
  listImageDrafts(): Promise<LocalImageDraftRecord[]>;
  deleteImageDraft(id: string): Promise<void>;
  putKnowledgePack(pack: OfflineKnowledgePackCache): Promise<void>;
  getKnowledgePack(locale: string): Promise<OfflineKnowledgePackCache | null>;
  putWeatherSnapshot(snapshot: CachedWeatherSnapshot): Promise<void>;
  getLatestWeatherSnapshot(): Promise<CachedWeatherSnapshot | null>;
}

function requestToPromise<T>(req: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error ?? new Error("IndexedDB request failed"));
  });
}

function txComplete(tx: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error ?? new Error("IndexedDB transaction failed"));
    tx.onabort = () => reject(tx.error ?? new Error("IndexedDB transaction aborted"));
  });
}

export class InMemoryOfflineStore implements OfflineStore {
  readonly backend = "memory" as const;
  private fields = new Map<string, FieldRecord>();
  private mutations = new Map<string, QueuedMutationRecord>();
  private images = new Map<string, LocalImageDraftRecord>();
  private kbPacks = new Map<string, OfflineKnowledgePackCache>();
  private weather = new Map<string, CachedWeatherSnapshot>();

  async putFieldDraft(field: FieldRecord): Promise<void> {
    this.fields.set(field.id, field);
  }

  async listFieldDrafts(): Promise<FieldRecord[]> {
    return Array.from(this.fields.values());
  }

  async deleteFieldDraft(id: string): Promise<void> {
    this.fields.delete(id);
  }

  async putMutation(mutation: QueuedMutationRecord): Promise<void> {
    this.mutations.set(mutation.id, mutation);
  }

  async getMutation(id: string): Promise<QueuedMutationRecord | null> {
    return this.mutations.get(id) ?? null;
  }

  async listMutations(): Promise<QueuedMutationRecord[]> {
    return Array.from(this.mutations.values()).sort((a, b) =>
      b.createdAt.localeCompare(a.createdAt)
    );
  }

  async deleteMutation(id: string): Promise<void> {
    this.mutations.delete(id);
  }

  async putImageDraft(image: LocalImageDraftRecord): Promise<void> {
    this.images.set(image.id, image);
  }

  async listImageDrafts(): Promise<LocalImageDraftRecord[]> {
    return Array.from(this.images.values()).sort((a, b) =>
      b.capturedAt.localeCompare(a.capturedAt)
    );
  }

  async deleteImageDraft(id: string): Promise<void> {
    this.images.delete(id);
  }

  async putKnowledgePack(pack: OfflineKnowledgePackCache): Promise<void> {
    this.kbPacks.set(pack.languageCode, pack);
  }

  async getKnowledgePack(locale: string): Promise<OfflineKnowledgePackCache | null> {
    return this.kbPacks.get(locale) ?? null;
  }

  async putWeatherSnapshot(snapshot: CachedWeatherSnapshot): Promise<void> {
    this.weather.set(snapshot.id, snapshot);
  }

  async getLatestWeatherSnapshot(): Promise<CachedWeatherSnapshot | null> {
    const items = Array.from(this.weather.values()).sort((a, b) =>
      b.retrievedAt.localeCompare(a.retrievedAt)
    );
    return items[0] ?? null;
  }
}

export class IndexedDbOfflineStore implements OfflineStore {
  readonly backend = "indexeddb" as const;
  private dbPromise: Promise<IDBDatabase> | null = null;

  private open(): Promise<IDBDatabase> {
    if (this.dbPromise) return this.dbPromise;
    this.dbPromise = new Promise((resolve, reject) => {
      const req = window.indexedDB.open(DB_NAME, DB_VERSION);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(STORE_FIELDS)) {
          db.createObjectStore(STORE_FIELDS, { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains(STORE_MUTATIONS)) {
          db.createObjectStore(STORE_MUTATIONS, { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains(STORE_IMAGES)) {
          db.createObjectStore(STORE_IMAGES, { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains(STORE_KB_PACKS)) {
          db.createObjectStore(STORE_KB_PACKS, { keyPath: "languageCode" });
        }
        if (!db.objectStoreNames.contains(STORE_WEATHER)) {
          db.createObjectStore(STORE_WEATHER, { keyPath: "id" });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error ?? new Error("Failed to open IndexedDB"));
    });
    return this.dbPromise;
  }

  async putFieldDraft(field: FieldRecord): Promise<void> {
    const db = await this.open();
    const tx = db.transaction(STORE_FIELDS, "readwrite");
    tx.objectStore(STORE_FIELDS).put(field);
    await txComplete(tx);
  }

  async listFieldDrafts(): Promise<FieldRecord[]> {
    const db = await this.open();
    const tx = db.transaction(STORE_FIELDS, "readonly");
    return (await requestToPromise(tx.objectStore(STORE_FIELDS).getAll())) as FieldRecord[];
  }

  async deleteFieldDraft(id: string): Promise<void> {
    const db = await this.open();
    const tx = db.transaction(STORE_FIELDS, "readwrite");
    tx.objectStore(STORE_FIELDS).delete(id);
    await txComplete(tx);
  }

  async putMutation(mutation: QueuedMutationRecord): Promise<void> {
    const db = await this.open();
    const tx = db.transaction(STORE_MUTATIONS, "readwrite");
    tx.objectStore(STORE_MUTATIONS).put(mutation);
    await txComplete(tx);
  }

  async getMutation(id: string): Promise<QueuedMutationRecord | null> {
    const db = await this.open();
    const tx = db.transaction(STORE_MUTATIONS, "readonly");
    const hit = (await requestToPromise(tx.objectStore(STORE_MUTATIONS).get(id))) as
      | QueuedMutationRecord
      | undefined;
    return hit ?? null;
  }

  async listMutations(): Promise<QueuedMutationRecord[]> {
    const db = await this.open();
    const tx = db.transaction(STORE_MUTATIONS, "readonly");
    const all = (await requestToPromise(
      tx.objectStore(STORE_MUTATIONS).getAll()
    )) as QueuedMutationRecord[];
    return all.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  }

  async deleteMutation(id: string): Promise<void> {
    const db = await this.open();
    const tx = db.transaction(STORE_MUTATIONS, "readwrite");
    tx.objectStore(STORE_MUTATIONS).delete(id);
    await txComplete(tx);
  }

  async putImageDraft(image: LocalImageDraftRecord): Promise<void> {
    const db = await this.open();
    const tx = db.transaction(STORE_IMAGES, "readwrite");
    tx.objectStore(STORE_IMAGES).put(image);
    await txComplete(tx);
  }

  async listImageDrafts(): Promise<LocalImageDraftRecord[]> {
    const db = await this.open();
    const tx = db.transaction(STORE_IMAGES, "readonly");
    const all = (await requestToPromise(
      tx.objectStore(STORE_IMAGES).getAll()
    )) as LocalImageDraftRecord[];
    return all.sort((a, b) => b.capturedAt.localeCompare(a.capturedAt));
  }

  async deleteImageDraft(id: string): Promise<void> {
    const db = await this.open();
    const tx = db.transaction(STORE_IMAGES, "readwrite");
    tx.objectStore(STORE_IMAGES).delete(id);
    await txComplete(tx);
  }

  async putKnowledgePack(pack: OfflineKnowledgePackCache): Promise<void> {
    const db = await this.open();
    const tx = db.transaction(STORE_KB_PACKS, "readwrite");
    tx.objectStore(STORE_KB_PACKS).put(pack);
    await txComplete(tx);
  }

  async getKnowledgePack(locale: string): Promise<OfflineKnowledgePackCache | null> {
    const db = await this.open();
    const tx = db.transaction(STORE_KB_PACKS, "readonly");
    const hit = (await requestToPromise(tx.objectStore(STORE_KB_PACKS).get(locale))) as
      | OfflineKnowledgePackCache
      | undefined;
    return hit ?? null;
  }

  async putWeatherSnapshot(snapshot: CachedWeatherSnapshot): Promise<void> {
    const db = await this.open();
    const tx = db.transaction(STORE_WEATHER, "readwrite");
    tx.objectStore(STORE_WEATHER).put(snapshot);
    await txComplete(tx);
  }

  async getLatestWeatherSnapshot(): Promise<CachedWeatherSnapshot | null> {
    const db = await this.open();
    const tx = db.transaction(STORE_WEATHER, "readonly");
    const all = (await requestToPromise(
      tx.objectStore(STORE_WEATHER).getAll()
    )) as CachedWeatherSnapshot[];
    all.sort((a, b) => b.retrievedAt.localeCompare(a.retrievedAt));
    return all[0] ?? null;
  }
}

export function createOfflineStore(): OfflineStore {
  if (typeof window !== "undefined" && typeof window.indexedDB !== "undefined") {
    return new IndexedDbOfflineStore();
  }
  return new InMemoryOfflineStore();
}
