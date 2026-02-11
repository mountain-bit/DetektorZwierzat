using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using DetektorZwierzat.Models;

namespace DetektorZwierzat.Services
{
    public class VideoService
    {
        public IEnumerable<VideoInfo> GetVideosFromFolder(string folderPath)
        {
            if (string.IsNullOrEmpty(folderPath) || !Directory.Exists(folderPath))
            {
                return Enumerable.Empty<VideoInfo>();
            }

            try
            {
                var mp4Files = Directory.GetFiles(folderPath, "*.mp4", SearchOption.TopDirectoryOnly);
                var videoInfos = new List<VideoInfo>();

                foreach (var filePath in mp4Files)
                {
                    var fileInfo = new FileInfo(filePath);
                    var videoInfo = new VideoInfo
                    {
                        FilePath = filePath,
                        FileName = fileInfo.Name,
                        DateTime = fileInfo.CreationTime,
                        AdditionalInfo = ""
                    };
                    videoInfos.Add(videoInfo);
                }

                return videoInfos.OrderByDescending(v => v.DateTime);
            }
            catch (Exception)
            {
                // Log error or handle as needed
                return Enumerable.Empty<VideoInfo>();
            }
        }
    }
}
