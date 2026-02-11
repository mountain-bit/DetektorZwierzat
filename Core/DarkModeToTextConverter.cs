using System;
using System.Globalization;
using System.Windows.Data;

namespace DetektorZwierzat.Core
{
    public class DarkModeToTextConverter : IValueConverter
    {
        public object Convert(object value, Type targetType, object parameter, CultureInfo culture)
        {
            if (value is bool isDarkMode)
            {
                return isDarkMode ? "🌙 Tryb Ciemny" : "☀️ Tryb Jasny";
            }
            return "Tryb";
        }

        public object ConvertBack(object value, Type targetType, object parameter, CultureInfo culture)
        {
            throw new NotImplementedException();
        }
    }
}
