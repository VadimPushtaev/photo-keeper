namespace PhotoKeeper

/-- A listing entry. Paths carry filesystem bytes and a negative size means unknown.
The time parameter lets a caller retain its timestamp representation. -/
structure RemoteFile (time : Type := Int) where
  path : ByteArray
  size : Int
  modified : Option time
  checksum : Option (String × String)

end PhotoKeeper
