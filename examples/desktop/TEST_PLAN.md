# File recovery utility test plan

An educational manual-testing plan for a desktop product. The scenarios were not executed in Disk Drill; no results are claimed here. Supported file systems and product guarantees are clarified before starting.

## Preparation

Use a separate virtual machine and a copy of an artificial disk image. For each source file, record the path, size, and SHA-256. The set includes: an empty file, small and large files, Unicode names, nested directories, identical names in different directories, text, images, and archives. Save recovered files to a different virtual medium.

Record the application and OS version, file system, image size, user permissions, free space, scan settings, and source hashes. For each check, restore the lab to its initial state.

## Scenarios

| Priority | Check | Expected result |
| --- | --- | --- |
| P0 | Scanning an image with a known file set | Found objects match the supported scenarios; unknown and partially recoverable objects are clearly marked. |
| P0 | Recovering fully accessible files | Size and SHA-256 match the originals; the file opens in its intended application. |
| P0 | Selecting the source medium as the save location | The app warns about overwrite risk and behaves according to documented restrictions. |
| P0 | Not enough space on the target medium | A clear error, already-recovered files are not corrupted; no false success message. |
| P0 | No read permission on the source or write permission for the result | A permission prompt or an explicit error; no infinite wait and no lost state. |
| P1 | Cancelling a scan and rerunning it | The process terminates cleanly and resources are released; the next run works. |
| P1 | Source becomes unavailable during scanning | A handled error, the app stays functional; no false completion. |
| P1 | Unicode, long paths, and identical names | Names are preserved according to OS limits; conflicts do not cause silent overwrite. |
| P1 | Corrupted file and partial recovery | The status matches the actual usability of the result; a corrupted file is not declared intact. |
| P1 | Re-recovering into a populated directory | An explicit conflict policy; the chosen action is applied consistently. |
| P2 | Different image sizes and file counts | Duration, memory, and UI responsiveness are measured; compared against agreed limits. |
| P2 | Verifying a defect fix on a new build | Repeat the original steps and neighboring scenarios; tie the result to a specific build version. |

## Example defect structure

Title: "When the write to the target medium is denied, the UI reports a successful recovery" — a hypothetical defect to demonstrate formatting.

- Environment: exact OS and application versions, file system, permissions, the image and its checksum.
- Preconditions: writing to the target medium is denied; the source contains one verifiable file.
- Steps: open the source → select the file → specify the target directory → run recovery.
- Expected: a message about the missing write permission, with no success status.
- Actual: filled in only after reproduction; attach the log, screenshot, and directory state.
- After the fix: check the write denial, an available directory, insufficient space, and a rerun.
