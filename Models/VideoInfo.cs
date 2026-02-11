using System;

namespace DetektorZwierzat.Models
{
    public class VideoInfo
    {
        public string FileName { get; set; } = string.Empty;
        public DateTime DateTime { get; set; }
        public string FilePath { get; set; } = string.Empty;
        public string AdditionalInfo { get; set; } = string.Empty;

        public VideoInfo()
        {
        }

        public VideoInfo(string filePath, DateTime dateTime, string additionalInfo = "")
        {
            FilePath = filePath;
            FileName = System.IO.Path.GetFileName(filePath);
            DateTime = dateTime;
            AdditionalInfo = additionalInfo;
        }
    }
}
