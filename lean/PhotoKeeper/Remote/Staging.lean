import PhotoKeeper.Storage.Scan

namespace PhotoKeeper.Remote.Staging

def stagePrefix := ".photo-keeper-stage-"

def candidate (entry : Storage.Entry) : Bool :=
  entry.errno == 0 && entry.kind == "file" &&
    (String.fromUTF8? entry.name).any (·.startsWith stagePrefix)

def dayNs : Int := 86400 * 1000000000

def identity (pathHex inode : String) := pathHex ++ " " ++ inode

/-- Only read a record under its exclusive lock. Look up the directory only
after the record passes the age and destination checks. -/
def mayRemove [Monad m] (now : Int) (locked : Bool) (modified : m Int)
    (readRecord : m String) (pathHex : String) (directoryInode : m (Option String)) : m Bool := do
  unless locked do return false
  if (← modified) > now - dayNs then return false
  let expected ← readRecord
  unless expected.startsWith (pathHex ++ " ") do return false
  let some ino ← directoryInode | return false
  return expected == identity pathHex ino

end PhotoKeeper.Remote.Staging
