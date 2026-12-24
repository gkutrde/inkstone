package app.tauri.inkstone_saf

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.result.ActivityResult
import app.tauri.Logger
import app.tauri.annotation.ActivityCallback
import app.tauri.annotation.Command
import app.tauri.annotation.InvokeArg
import app.tauri.annotation.TauriPlugin
import app.tauri.plugin.Invoke
import app.tauri.plugin.JSArray
import app.tauri.plugin.JSObject
import app.tauri.plugin.Plugin
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.UUID
import org.json.JSONObject

@InvokeArg
class WriteDocumentOptions {
  var defaultName: String? = null
  var mimeType: String? = null
  var exportTempPath: String? = null
}

@TauriPlugin
class SafPlugin(private val activity: Activity) : Plugin(activity) {

  @Command
  fun pickMarkdown(invoke: Invoke) {
    try {
      val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
        addCategory(Intent.CATEGORY_OPENABLE)
        type = "*/*"
        // Markdown files are often reported as octet-stream by providers.
        putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("text/*", "application/octet-stream", "text/markdown"))
        putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
      }
      startActivityForResult(invoke, intent, "safPickResult")
    } catch (ex: Exception) {
      val message = ex.message ?: "无法打开 Android 文件选择器"
      Logger.error(message)
      invoke.reject(message)
    }
  }

  @ActivityCallback
  fun safPickResult(invoke: Invoke, result: ActivityResult) {
    val data = result.data
    if (result.resultCode != Activity.RESULT_OK || data == null) {
      val response = JSObject()
      response.put("files", JSArray())
      invoke.resolve(response)
      return
    }

    val createdFiles = ArrayList<File>()
    try {
      val importDir = File(activity.cacheDir, "inkstone-imports")
      if (!importDir.exists()) {
        if (!importDir.mkdirs() && !importDir.exists()) {
          throw IOException("无法创建导入暂存目录")
        }
      }
      if (!importDir.isDirectory) {
        throw IOException("导入暂存路径不是目录")
      }

      val responseFiles = JSArray()
      val candidates = ArrayList<Uri>()
      data.data?.let { candidates.add(it) }
      val clipData = data.clipData
      if (clipData != null) {
        for (index in 0 until clipData.itemCount) {
          clipData.getItemAt(index).uri?.let { candidates.add(it) }
        }
      }
      val uniqueUris = ArrayList<Uri>()
      for (uri in candidates) {
        if (!uniqueUris.contains(uri)) {
          uniqueUris.add(uri)
        }
      }

      for (uri in uniqueUris) {
        val fileName = queryDisplayName(uri)
        val staged = File(importDir, UUID.randomUUID().toString() + ".md")
        createdFiles.add(staged)
        copyUriToFile(uri, staged)
        val entry = JSObject()
        entry.put("name", fileName)
        entry.put("tempPath", staged.absolutePath.replace('\\', '/'))
        responseFiles.put(entry)
      }
      val response = JSObject()
      response.put("files", responseFiles)
      invoke.resolve(response)
    } catch (ex: Exception) {
      for (created in createdFiles) {
        deleteTemporary(created)
      }
      val message = ex.message ?: "无法读取所选文件"
      Logger.error(message)
      invoke.reject(message)
    }
  }

  private fun queryDisplayName(uri: Uri): String {
    var found: String? = null
    try {
      val cursor = activity.contentResolver.query(
        uri,
        arrayOf(OpenableColumns.DISPLAY_NAME),
        null,
        null,
        null
      )
      if (cursor != null) {
        try {
          if (cursor.moveToFirst()) {
            val column = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (column >= 0) {
              found = cursor.getString(column)
            }
          }
        } finally {
          cursor.close()
        }
      }
    } catch (_: Exception) {
      // Some providers omit DISPLAY_NAME or reject projection queries. The
      // temporary copy can still proceed under the URI-derived fallback name.
    }
    val usable = found?.takeIf { it.isNotBlank() }
    return usable ?: uri.lastPathSegment?.takeIf { it.isNotBlank() } ?: "import.md"
  }

  private fun copyUriToFile(uri: Uri, destination: File) {
    val input = activity.contentResolver.openInputStream(uri)
      ?: throw IOException("无法打开所选文件: " + uri.toString())
    input.use { source ->
      FileOutputStream(destination).use { target ->
        source.copyTo(target)
      }
    }
  }

  @Command
  fun writeDocument(invoke: Invoke) {
    try {
      val options = invoke.parseArgs(WriteDocumentOptions::class.java)
      val defaultName = options.defaultName?.takeIf { it.isNotBlank() }
        ?: throw IllegalArgumentException("defaultName is required")
      val mimeType = options.mimeType?.takeIf { it.isNotEmpty() } ?: "text/plain"
      val exportTempPath = options.exportTempPath?.takeIf { it.isNotBlank() }
        ?: throw IllegalArgumentException("exportTempPath is required")
      val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
        addCategory(Intent.CATEGORY_OPENABLE)
        type = mimeType
        putExtra(Intent.EXTRA_TITLE, defaultName)
      }
      startActivityForResult(invoke, intent, "safWriteResult")
    } catch (ex: Exception) {
      val message = ex.message ?: "无法打开 Android 文档保存器"
      Logger.error(message)
      invoke.reject(message)
    }
  }

  @ActivityCallback
  fun safWriteResult(invoke: Invoke, result: ActivityResult) {
    var staged: File? = null
    try {
      val options = invoke.parseArgs(WriteDocumentOptions::class.java)
      val exportTempPath = options.exportTempPath?.takeIf { it.isNotBlank() }
        ?: throw IllegalArgumentException("exportTempPath is required")
      val cacheRoot = activity.cacheDir.canonicalFile
      val exportDir = File(cacheRoot, "inkstone-exports").canonicalFile
      if (exportDir.parentFile != cacheRoot || exportDir.name != "inkstone-exports" || !exportDir.isDirectory) {
        invoke.reject("Invalid export directory")
        return
      }
      val candidate = File(exportTempPath).canonicalFile
      // Only regular files staged by Rust directly in the dedicated private
      // export directory may be read or deleted. canonicalFile resolves links,
      // and the directory check rejects a cache subdirectory swapped for one.
      if (candidate.parentFile != exportDir) {
        invoke.reject("Invalid exportTempPath")
        return
      }
      staged = candidate

      val destination = result.data?.data
      if (result.resultCode == Activity.RESULT_OK && destination != null) {
        if (!candidate.isFile) {
          throw IOException("导出暂存文件不存在")
        }
        val output = activity.contentResolver.openOutputStream(destination, "wt")
          ?: throw IOException("无法打开目标文档")
        output.use { target ->
          candidate.inputStream().use { source ->
            source.copyTo(target)
          }
        }
        deleteTemporary(candidate)
        val response = JSObject()
        response.put("uri", destination.toString())
        invoke.resolve(response)
      } else {
        deleteTemporary(candidate)
        val response = JSObject()
        response.put("uri", JSONObject.NULL)
        invoke.resolve(response)
      }
    } catch (ex: Exception) {
      deleteTemporary(staged)
      val message = ex.message ?: "无法写入目标文档"
      Logger.error(message)
      invoke.reject(message)
    }
  }

  private fun deleteTemporary(file: File?) {
    if (file == null) return
    try {
      file.delete()
    } catch (_: Exception) {
      // Best-effort cleanup of a single regular cache file.
    }
  }
}
