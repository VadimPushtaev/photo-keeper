import PhotoKeeper.Remote.Transport
import PhotoKeeper.Storage.Digest

namespace PhotoKeeper.Remote

def digest (client : App.Client) (path : ByteArray) (kind : String) : IO String :=
  if kind == "quickxor" || kind == "mailru" then Transport.hashsum client kind path
  else Storage.localDigest path kind

end PhotoKeeper.Remote
