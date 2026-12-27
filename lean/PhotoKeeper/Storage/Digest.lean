import PhotoKeeper.Storage.Host

namespace PhotoKeeper.Storage
open LeanPy.Python

def dropboxBlockSize : Nat := 4 * 1024 * 1024

/-- The buffered file yields complete 4 MiB blocks followed by at most one short block.
Hash each nonempty block, then hash the concatenated 32-byte digests. -/
private partial def hashBlocks (file aggregate : Py) : IO Unit := do
  let chunk ← file.callMethod "read" #[← Py.ofInt dropboxBlockSize]
  if (← chunk.length) == 0 then return
  let block ← call "hashlib" "sha256" #[chunk]
  discard <| aggregate.callMethod "update" #[← block.callMethod "digest" #[]]
  hashBlocks file aggregate

def localDigest (p : ByteArray) (kind : String) : IO String := do
  let file ← call "builtins" "open" #[← pyPath p, ← Py.ofString "rb"]
  try
    let hasher ← if kind == "dropbox" then do
      let aggregate ← call "hashlib" "sha256" #[]
      hashBlocks file aggregate
      pure aggregate
    else call "hashlib" "file_digest" #[file, ← Py.ofString kind]
    (← hasher.callMethod "hexdigest" #[]).toString'
  finally discard <| file.callMethod "close" #[]

def sha256 (bytes : ByteArray) : IO String := do
  let hasher ← call "hashlib" "sha256" #[← Py.ofBytes bytes]
  (← hasher.callMethod "hexdigest" #[]).toString'

end PhotoKeeper.Storage
