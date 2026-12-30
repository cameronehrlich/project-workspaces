// Recovery reads upload metadata only. The separate eviction mode never unlinks files.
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

// A valid cloud-only file need not be downloaded or purgeable to be recoverable.
func uploadState(_ item: Item) throws -> String {
  let url = URL(fileURLWithPath: item.path)
  guard item.path.hasPrefix(cloud.path + "/"),
    url.resolvingSymlinksInPath().path == item.path else { return "unknown" }
  let v = try url.resourceValues(forKeys: keys)
  var s = stat()
  // A directory supplied for upload inspection is an opaque package boundary.
  // This does not allow directories in the separate eviction check.
  guard lstat(item.path, &s) == 0,
    (s.st_mode & S_IFMT == S_IFREG || s.st_mode & S_IFMT == S_IFDIR),
    s.st_dev == item.device, s.st_ino == item.inode, s.st_size == item.size,
    ns(s.st_mtimespec) == item.modified, ns(s.st_ctimespec) == item.changed,
    v.isUbiquitousItem == true else { return "unknown" }
  if v.ubiquitousItemHasUnresolvedConflicts == true { return "conflict" }
  if v.ubiquitousItemUploadingError != nil || v.ubiquitousItemDownloadingError != nil {
    return "error"
  }
  if v.ubiquitousItemIsUploading == true || v.ubiquitousItemIsUploaded == false {
    return "pending"
  }
  guard v.ubiquitousItemIsUploaded == true, v.ubiquitousItemIsUploading == false,
    v.ubiquitousItemHasUnresolvedConflicts == false else { return "unknown" }
  return "ok"
}

struct Batch: Decodable {
  let id: Int
  let items: [Item]
}

let decoder = JSONDecoder()
if evict {
  var next = 1
  while let line = readLine() {
    guard let batch = try? decoder.decode(Batch.self, from: Data(line.utf8)),
          batch.id == next, !batch.items.isEmpty else { exit(1) }
    for item in batch.items {
      guard autoreleasepool(invoking: { try? check(item) }) == "ok" else { exit(1) }
    }
    print("ok \(next) \(batch.items.count)")
    fflush(stdout)
    next += 1
  }
} else {
  let input = try decoder.decode(
    [Item].self, from: FileHandle.standardInput.readDataToEndOfFile())
  let uploads = CommandLine.arguments.dropFirst().first == "uploads"
  for item in input {
    print(autoreleasepool {
      (try? (uploads ? uploadState(item) : check(item))) ?? "provider error"
    })
  }
}
