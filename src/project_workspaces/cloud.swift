// Only the iCloud download operation lives here. Never move or unlink shared files.
import Foundation

struct Item: Decodable {
  let path: String
  let device: UInt64
  let inode: UInt64
  let size: Int64
  let modified: Int64
  let changed: Int64
}
let fm = FileManager.default
let evict = CommandLine.arguments.dropFirst().first == "evict"
let cloud = fm.homeDirectoryForCurrentUser.appendingPathComponent(
  "Library/Mobile Documents/com~apple~CloudDocs/Projects")
let keys: Set<URLResourceKey> = [
  .isUbiquitousItemKey, .ubiquitousItemIsUploadedKey,
  .ubiquitousItemIsUploadingKey, .ubiquitousItemIsDownloadingKey,
  .ubiquitousItemHasUnresolvedConflictsKey, .ubiquitousItemUploadingErrorKey,
  .ubiquitousItemDownloadingErrorKey, .ubiquitousItemDownloadingStatusKey,
  .isPurgeableKey, .isRegularFileKey, .isPackageKey,
]

func ns(_ time: timespec) -> Int64 {
  Int64(time.tv_sec) * 1_000_000_000 + Int64(time.tv_nsec)
}

func check(_ item: Item) throws -> String {
  let url = URL(fileURLWithPath: item.path)
  let prefix = cloud.path + "/"
  guard item.path.hasPrefix(prefix), url.resolvingSymlinksInPath().path == item.path else {
    return "path"
  }
  let relative = item.path.dropFirst(prefix.count).split(separator: "/")
  guard relative.count >= 3, ["archive", "assets"].contains(relative[1]) else { return "path" }
  let v = try url.resourceValues(forKeys: keys)
  guard v.isRegularFile == true, v.isUbiquitousItem == true,
    v.ubiquitousItemIsUploaded == true, v.ubiquitousItemIsUploading == false,
    v.ubiquitousItemIsDownloading == false, v.ubiquitousItemDownloadingStatus == .current,
    v.ubiquitousItemHasUnresolvedConflicts == false,
    v.ubiquitousItemUploadingError == nil, v.ubiquitousItemDownloadingError == nil
  else { return "unverified iCloud state" }
  guard v.isPurgeable == true else { return "pinned or unavailable for eviction" }
  var parent = url.deletingLastPathComponent()
  while parent.path.hasPrefix(prefix) {
    let dir = try parent.resourceValues(forKeys: [.isPackageKey])
    guard dir.isPackage == false else { return "package or unknown container" }
    parent.deleteLastPathComponent()
  }
  var s = stat()
  guard lstat(item.path, &s) == 0, s.st_mode & S_IFMT == S_IFREG, s.st_nlink == 1,
    s.st_dev == item.device, s.st_ino == item.inode, s.st_size == item.size,
    ns(s.st_mtimespec) == item.modified, ns(s.st_ctimespec) == item.changed
  else { return "changed" }
  if evict { try fm.evictUbiquitousItem(at: url) }
  return "ok"
}

let input = try JSONDecoder().decode(
  [Item].self, from: FileHandle.standardInput.readDataToEndOfFile())
for item in input {
  let result = (try? check(item)) ?? "provider error"
  print(result)
  fflush(stdout)
  if evict && result != "ok" { break }
}
